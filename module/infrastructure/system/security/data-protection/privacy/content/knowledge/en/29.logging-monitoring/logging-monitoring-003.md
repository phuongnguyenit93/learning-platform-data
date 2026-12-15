# Masking identifiers in logs

> **Chapter:** Logging and Monitoring  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — privacy protection across the entire personal data lifecycle: purpose specification, collection minimization, transparent notice, fulfilling data subject rights, Privacy by Design, sharing, retention, data deletion, and privacy impact assessment.

## Learning objectives

After this lesson, learners will be able to:

1. Identify **identifiers** in application logs, audit logs, traces, metrics, access logs, and third-party logs.
2. Distinguish between **omitting from logs**, **masking/redaction**, **tokenization**, **HMAC-based pseudonymization**, and **true anonymization**; choose the right approach for operational goals.
3. Design structured logs using an allowlist of fields, protecting data from generation to deletion.
4. Preserve incident investigation, reconciliation, and request tracing capabilities without indiscriminate collection of personal data.
5. Test to detect identifiers leaking via free-form messages, exceptions, URLs, headers, trace metadata, and log export paths.

## 1. Problem: logs can become a secondary personal data store

To diagnose a failure, a developer might log:

~~~text
Login failed for email=mai.nguyen@example.test, userId=938127,
ip=203.0.113.42, url=/login?email=mai.nguyen%40example.test
~~~

This log line is useful for lookup but exposes email, account ID, IP address, and URL content. When logs are shipped to aggregators, monitoring platforms, dashboards, alerting tools, or service providers, the data can be further copied, indexed, and retained longer than in the business database.

**Masking identifiers in logs** is a measure to reduce the ability to identify individuals or expose sensitive identifiers through logs. The right starting point is **reviewing which data truly must be logged**. If a field is not needed for the monitoring purpose, drop it rather than logging it and masking it afterward.

In the **Logging and Monitoring** chapter, the sufficient requirement is: know what event occurred, in which component, when, with what outcome, and how to correlate technical events when needed; while using personally identifiable information only when there is a specific purpose, appropriate access controls, and a suitable retention period.

### 1.1. Which identifiers require attention?

An identifier is any value that can identify, distinguish, or link a record to a person, device, session, or account. A value that does not display a real name can still become **personal data** if the organization can combine it with a mapping table or other information.

| Category | Examples | Risk in logs | Default handling |
| --- | --- | --- | --- |
| Direct identifiers | Full name, email, phone number, national ID, passport number | A single log line can identify a person | **Do not log** if unnecessary; if display is needed, mask by context and restrict viewers |
| Account identifiers | `userId`, `customerId`, `employeeId`, record ID | Links behavioral history to an individual across systems | Use scoped keyed pseudonyms; consider omitting entirely if only counts are needed |
| Device and network identifiers | IP, cookie ID, advertising ID, device ID, fingerprint | Tracks devices, approximate location, and behavior | Log only network/device info needed for security; coarsen or tokenize per policy |
| Session and transaction identifiers | Session ID, reset token, magic link, transaction ID, tokenized URL | Exploited for unauthorized access, cross-session linkage, or secret leaks | Never log auth tokens; for transactions, log safe reference IDs only when truly needed |
| Authentication secrets | Passwords, API keys, Bearer tokens, session cookies, private keys | Can be used immediately for privilege takeover | **Fully redact before writing**; do not mask only a few characters |
| Indirect data in content | Delivery address, free-text, stack traces containing payloads, query string data | Identifiers leak even without an explicit `userId` field | Do not log payloads by default; control exceptions, URLs, headers, and automatic metadata |

Note: a randomly generated `requestId` to trace **a single request** is usually far more useful than logging an email or phone number. However, if `requestId` can be joined with identifying data across another system, it still requires proper access governance and lifecycle management.

## 2. Distinguishing identifier protection techniques

Do not use the word "masking" to refer to every data transformation. Each approach yields a different level of protection and operational capability.

| Technique | Illustration on synthetic value | Reversible / linkable? | When to use |
| --- | --- | --- | --- |
| **Omission (data minimization)** | No `email` field present | No raw data in logs | Default priority for unnecessary identifiers |
| **Redaction** | `"authorization": "[REDACTED]"` | Cannot be recovered from redacted field | Authentication tokens, session cookies, passwords, access secrets |
| **Partial masking** | `"email": "m***@e***.test"` | May still be identifiable when combined with other info | Support screens with a justified need to partially verify a value |
| **Tokenization with mapping table** | `"subjectRef": "sub_tok_7K..."` | Parties with mapping store access can recover or look up | Need to tie events to identity while isolating the original identifier |
| **HMAC pseudonymization** | `"subjectRef": "sub_hmac_v3_5c..."` | Links events under same scope/key; key holders can recompute from candidates | Need to group events by the same subject without logging raw `userId` |
| **Aggregated anonymization** | `"loginFailureCount": 27` | Only when reasonable identifiability is eliminated from data and context | Summary dashboards, trend statistics |

**Partial masking does not equal anonymization.** An email formatted as `m***@e***.test` may still suffice for someone with background knowledge to identify the user. A hashed, tokenized, or HMAC-derived `userId` may also remain personal data if it can still be linked to a real person.

### 2.1. Omit, redact, or partially mask?

Choose the protection level based on purpose:

- **Goal is merely counting errors:** log `errorCode`, `service`, `timestamp`, `status`, and counts; omit identifiers.
- **Goal is tracing a single request across multiple services:** use a securely generated `requestId`/`traceId`; no email needed.
- **Goal is viewing multiple events for the same subject over a limited timeframe:** consider a pseudonymized `subjectRef` using a dedicated key/namespace, stored short-term with controlled lookup permissions.
- **Goal is assisting user verification:** partial info may be displayed on a role-restricted UI; **do not conclude that this partial info must be stored in every log**.
- **Goal is fraud/security investigation with specific requirements:** more detailed data may be needed in a dedicated monitoring store with stricter permissions, purpose, retention, and auditing; avoid dumping it into general application logs.

### 2.2. Why not use `SHA-256(email)` directly?

Emails, phone numbers, identifiers with predictable formats, or values from a small space can be tested via dictionary attacks. If logs expose a plain hash of an email, an attacker can hash candidate email lists and match them. Unkeyed hashes also produce the same output across multiple systems, increasing unintended linkability.

**HMAC** with an organization-managed secret key is better suited when a deterministic linkage value is genuinely needed:

~~~text
subjectRef = HMAC-SHA256(secret_key, purpose || tenant_scope || canonical_identifier)
~~~

Here `purpose` and `tenant_scope` provide domain separation to prevent sharing tokens across purposes or tenants; identifier canonicalization rules must be clearly defined before computation. Only systems authorized to use the key can compute the same value from a candidate. HMAC **does not automatically make data anonymous**: the same token still links activities within its scope, and the organization holding the key can still identify the individual.

HMAC keys should be managed by KMS or an approved secret management system. Never hardcode keys in source, write them to logs, or share keys with JWT signing or other cryptographic purposes. Define key versions, applicability scope, and a rotation plan; rotating keys changes linkability between old and new data, which must be accounted for upfront.

## 3. Designing structured logs under Privacy by Design

**Privacy by Design** requires reducing risk when designing the log schema. An effective approach is to include only approved fields in logs and generate pseudonymized fields right at event emission.

### 3.1. Recommended schema

A safe operational event might include:

| Field | Role | Notes |
| --- | --- | --- |
| `timestamp` | Establish event order | Avoid leaking personal data via field content |
| `eventName` | Standardized event name, e.g. `profile.update` | Use predefined event codes; never concatenate user data into names |
| `severity` | `INFO`, `WARN`, `ERROR` | Keep consistent for easier analysis |
| `service`, `environment` | Originating component and environment | Do not put secrets in environment names or labels |
| `requestId`/`traceId` | Trace execution flow | Generate randomly, manage propagation and validation; never substitute session tokens |
| `result`, `errorCode` | Outcome, error classification | Use fixed error codes; avoid messages containing request bodies |
| `subjectRef` (optional) | Correlate events for the same subject when legitimately needed | Scoped HMAC/token with protected key; do not allow all dashboards to view by default |
| `durationMs` | Measure performance | Use metrics without attaching personally identifiable info directly |

**Example of what not to log** (values below are purely synthetic data):

~~~json
{
  "level": "ERROR",
  "message": "Login failed for mai.nguyen@example.test",
  "userId": "938127",
  "phone": "0901234567",
  "ip": "203.0.113.42",
  "url": "/login?email=mai.nguyen%40example.test",
  "authorization": "Bearer eyJ...example..."
}
~~~

**Alternative example for standard application logs:**

~~~json
{
  "timestamp": "2026-11-30T03:00:00Z",
  "severity": "WARN",
  "eventName": "auth.login",
  "service": "identity-api",
  "environment": "production",
  "requestId": "ab3bf0b9-902f-4dfa-89fb-6a8c6f99bb0a",
  "result": "denied",
  "errorCode": "AUTH_INVALID_CREDENTIALS"
}
~~~

If correlating events by subject is genuinely required, add `subjectRef` under a separate policy and restrict who can query it; do not automatically add it to every log line. For **failed logins prior to authentication**, the submitted identifier is untrusted input; avoid arbitrarily creating logs indexed by mistyped emails, as this can enable third-party tracking or account enumeration leaks.

### 3.2. Choosing the right processing point

~~~mermaid
flowchart LR
    A["HTTP / Event / Job"] --> B["Business processing"]
    B --> C["Construct structured log<br/>via allowlist"]
    C --> D["Independent safety<br/>filter"]
    D --> E["Collector / Queue"]
    E --> F["Storage / Index"]
    F --> G["Dashboard / Alert"]
    F --> H["Report export / Sharing"]
~~~

Remove identifiers **right at log creation** to minimize the number of places that ever see plaintext. Filters at the logging SDK or collector serve as a **supplementary defense layer** for data slipping through from libraries/frameworks or legacy flows. Masking only after indexing into a centralized system is too late: plaintext has already been ingested, stored, and potentially replicated.

All log sources must apply the policy consistently: applications, reverse proxies, gateways, workers, message brokers, database audits, distributed tracing systems, monitoring agents, and vendor SDKs. A safe `logger.info` setup does not guarantee that web server access logs or APM are also safe.

## 4. Implementation example: building events with an allowlist

The TypeScript/Node.js example below demonstrates how to keep raw values out of the logger. The function receives an HMAC key provisioned via the real environment's secret management mechanism. Username, email, and request data are never passed directly into the log object.

~~~typescript
import { createHmac, randomUUID } from "node:crypto";

type Outcome = "success" | "denied";

type SafeAuditEvent = {
  timestamp: string;
  severity: "INFO" | "WARN";
  eventName: "profile.update";
  requestId: string;
  result: Outcome;
  subjectRef: string;
};

// Key must originate from a secret manager/KMS and be dedicated solely to this purpose.
// userId canonicalization must be standardized consistently across services.
function makeSubjectRef(userId: string, hmacKey: Buffer): string {
  const digest = createHmac("sha256", hmacKey)
    .update("privacy-log-subject:v3\u0000", "utf8")
    .update(userId, "utf8")
    .digest("hex");

  // Illustrative 128-bit reference derived from HMAC; never uses the raw string.
  return `sub_hmac_v3_${digest.slice(0, 32)}`;
}

function createProfileAuditEvent(
  userId: string,
  hmacKey: Buffer,
  result: Outcome
): SafeAuditEvent {
  return {
    timestamp: new Date().toISOString(),
    severity: result === "success" ? "INFO" : "WARN",
    eventName: "profile.update",
    requestId: randomUUID(),
    result,
    subjectRef: makeSubjectRef(userId, hmacKey),
  };
}

// Usage example:
// const event = createProfileAuditEvent(userId, scopedHmacKey, "success");
// structuredLogger.info(event); // logger must accept only allowlisted objects
~~~

**Limitations and prerequisites for using this pattern:**

1. The snippet only illustrates event structure and **is not a complete key management or audit solution**. Across multiple services, `requestId` should be created at the trusted ingress boundary and propagated throughout the request; do not regenerate it at each step if the goal is to trace the same request.
2. `subjectRef` is a fixed pseudonym within a scope that can link behavior; generate it only when needed, with controlled permissions and retention limits. HMAC truncation length must be chosen to keep collisions negligible at system scale.
3. `userId` normalization, purpose prefixes, tenant identifiers, and key versions must be standardized; if IDs can collide across tenants, include the tenant in the HMAC domain in a structured manner without ambiguous concatenation.
4. Avoid passing raw `request`, `response`, `user`, `headers`, or full exception objects directly into the logger. Do not let SDKs auto-serialize fields outside the allowlist.
5. Test the entire real log path, including logger layer, transport, formatter, collector, and log viewers. Production setups may need an independent safety filter even when the application already normalizes fields.

### 4.1. Why is an allowlist safer than regex alone?

Suppose a filter replaces strings resembling an email with `[MASKED]`. It can miss URL-encoded emails, non-standard casing, values inside nested JSON, escaped exceptions, or split substrings. Likewise, phone numbers have many formats and internal identifiers may not look like public data.

A better policy is:

1. **Allow only** predefined fields, data types, and event codes in logs.
2. Disallow free-form messages containing user-supplied content; use fixed templates and error codes.
3. Redact forbidden fields by field name/data source at both emission points and collectors.
4. Use pattern detection (regex, DLP scanners) as a testing and monitoring layer to spot leaks, not as the sole control.
5. Reject unknown fields by default instead of auto-serializing and hoping regexes catch them.

## 5. Common leak paths

### 5.1. URLs, query strings, and dynamic paths

Paths like `/users/938127/orders` or URLs like `/search?email=mai%40example.test` can leak into access logs, trace spans, APM, metric labels, or reverse proxies. Even if the application does not log emails, networking layers may automatically capture `http.target`, `url.full`, headers, or bodies.

Prefer logging **route templates** like `/users/{userId}/orders`, `http.method`, `statusCode`, response duration, and requestId. Avoid logging raw URLs and query strings. Sensitive data should not be placed in query strings from the API design stage, because URLs can also appear in browser history or intermediate systems.

### 5.2. Headers, cookies, and authentication tokens

Never log `Authorization`, `Cookie`, `Set-Cookie`, API keys, secrets, OTPs, reset tokens, or session IDs. When debugging authentication failures, use `errorCode` and permitted status metadata instead of printing tokens to compare. Partial masking like `eyJ...abc` can still leak metadata or part of a secret; for credentials, **full redaction** is the default.

### 5.3. Exceptions, stack traces, and payloads

Calls like `logger.error(err)` can cause libraries to record request bodies, SQL queries with literals, form data, URL parameters, or user details. Normalize error events into `errorClass`, `errorCode`, source location, and traceId; if stack traces are required, verify sanitization and access controls before forwarding.

Never write raw HTTP requests, domain objects, failed payloads, raw SQL containing customer data, or images/attachments into operational logs. For bugs reproducible only with specific data, use test environments with synthetic data or an approved special investigation mechanism.

### 5.4. Traces, metrics, alerts, and third-party tools

A trace may contain `span attributes`, `baggage`, operation names, or event messages. Metrics may have `userId` attached to labels, both leaking identity and exploding time-series cardinality. Alerts sent via email/chat may copy plaintext to people not authorized to view raw logs.

Include only general labels such as route template, service, and error category in metrics; avoid high-cardinality identifiers. Inspect OpenTelemetry/APM pipelines or equivalent tools, export policies, recipient permissions, and alert payloads. Taking dashboard screenshots, sending logs to vendors, and downloading CSVs are also **data sharing** activities that must be controlled.

## 6. Operating identifier-masked logs across the data lifecycle

Masking solves only part of the risk. Pseudonymized logs can still reveal access history, login behavior, or health/financial status if events and context disclose such details. The entire logging system must be governed by purpose and the personal data lifecycle.

| Stage | Questions to resolve | Recommended controls |
| --- | --- | --- |
| **Purpose specification** | Is this event needed for operations, audit, or security? Can aggregated metrics meet the goal? | Approved catalog of events and fields; collect only what is strictly needed |
| **Transparent notice** | Are users adequately informed about data processing for security, operations, or monitoring? | Align privacy notices, internal documentation, and applicable legal bases |
| **Log generation & transport** | Can sensitive fields enter logs before sanitization? Are connections to collectors protected? | Source allowlists, supplementary filters, encrypted channels, and service authentication |
| **Storage & analysis** | Who can search by `subjectRef`, export data, and run broad queries? | RBAC/ABAC, least privilege, access auditing, key protection, encryption at rest |
| **Sharing** | Which fields do APM/SIEM vendors or support teams genuinely need? | Minimize data before export, access control, agreements, and purpose limitation |
| **Retention** | Is keeping all logs for one year needed, or only 30 days for a specific goal? | Log classification, purpose/obligation-aligned retention, auto-delete/rotate, replica controls |
| **Data subject rights** | Can relevant data be located upon a valid request? | Controlled pseudonym lookup process, distinguishing data still required under obligations |
| **Deletion & end of lifecycle** | How are expired logs, indexes, archives, backups, and shared data handled? | TTL, lifecycle deletion, backup policy, post-restore event handling, deletion verification |
| **Privacy impact assessment** | What residual risks remain for behavioral linkage, re-identification, and leaks via monitoring tools? | Document data flows, risks, mitigations, and acceptance decisions |

**Log retention periods should not be decided simply because storage is cheap.** Application logs, security logs, and audit logs can have different purposes and durations. If laws or audit obligations require keeping certain logs, deletion-rights processes must recognize valid exceptions rather than promising immediate deletion of all data in every circumstance.

### 6.1. Structuring investigations when a subject must be identified

In most technical incidents, `requestId` suffices to trace the event sequence. For incidents requiring correlation of multiple interactions by the same account, `subjectRef` can be used after documenting a valid reason. Where mapping from `subjectRef` back to user identity is required, lookup or HMAC recomputation must be role-restricted, authorized, and audited.

Do not turn the HMAC key into a "master password" for any employee wanting to run lookups. Dashboard viewers usually only need to see pseudonymized IDs; services authorized to recompute tokens or access mapping tables must sit inside a stricter security boundary. When building dashboards, restrict arbitrary queries capable of inferring private behavior solely by joining tokens.

### 6.2. Trade-offs between traceability and privacy

| Option | Operational benefit | Risks and compensations |
| --- | --- | --- |
| Omit identifiers | Sharply reduces identifiable data, simplifies retention | Harder to trace a specific user's events; use requestId, traceId, or time-window investigation |
| Partial masking | Useful when visual verification is needed | Identity may be inferred; limit display scope, never treat as anonymous |
| Stable per-user HMAC | Easy to correlate events for same subject | Builds behavioral profiles over time; separate keys/scopes, set retention and lookup permissions |
| Token with mapping table | Enables reverse lookup under authorized workflows | Mapping table becomes a sensitive asset; enforce strict encryption, access control, and auditing |
| Detailed security logs in isolated store | Supports investigation of suspicious behavior | Requires clear purpose, restricted viewers, separate retention, periodic review |

## 7. Testing masking and monitoring for data leaks

Do not test only the `maskEmail()` function. You must prove that the **actual output** of the logging system contains no forbidden values across every transmission path and storage destination.

### 7.1. Testing matrix

| Scenario | Test data | Expectation |
| --- | --- | --- |
| Failed login | Synthetic email, synthetic phone, synthetic password | No email, phone, password, or token in app, proxy, or APM logs |
| API validation error | Nested JSON containing `customerId`, `address`, `notes` | Only approved error code and field name, no user values |
| Library exception | Error object containing URL, header, query string | Sanitizer filters both message/metadata or rejects logging the full object |
| User-scoped query | Account ID appearing in route | Only route template and requestId, no ID in URL logs |
| Cross-service tracing | Same request traversing gateway, worker, and API | Consistent requestId; no tokens/PII passed via trace baggage |
| Purpose-scoped HMAC | Same ID across two scopes or key versions | Different tokens when policy requires isolation; expected match within same scope |
| Key rotation | Old-key and new-key HMACs | Does not break authorized investigations; token history handled per policy |
| Export and alerting | Error alerts, CSV files, events sent to vendor | Raw identifiers are never reintroduced into notifications or shared destinations |
| Retention and recovery | Index TTL, object archive, backup restore | Expired logs are handled per policy and do not unexpectedly reappear |

### 7.2. Organizing practical tests

Use **sentinel values** that do not belong to real users, such as `privacy.test.user@example.test`, `PII_CANARY_PHONE_001`, `SECRET_CANARY_TOKEN_001`. Trigger API scenarios, error requests, background jobs, and events to ensure those values pass through code paths that may be logged.

Then inspect records **after they pass through collectors, indexes, and alerts**, not merely logger output in unit tests. Search for raw, URL-encoded, JSON-escaped, and commonly transformed variants. Verify canaries are stripped or handled per policy; **never** put real personal data or real secrets into test systems.

For HMAC, use dedicated test keys and fixed test vectors for determinism; do not judge "safety" merely because output looks unreadable. Testing access permissions on indexes, dashboards, lookup APIs, HMAC keys, and export permissions is also essential.

### 7.3. Post-deployment monitoring

Operational signals worth tracking include:

- Count or rate of events blocked for containing fields outside the allowlist.
- Detection of identifier patterns, credentials, or anomalous data in filtered log streams using appropriate DLP tooling.
- Schema changes introduced by SDKs, gateways, APM, logger libraries, or new releases.
- Anomalous access counts to sensitive logs, broad queries, and export actions.
- TTL deletion completion rates across indexes, archives, replicas, and recipient systems.
- Anomalies in key usage or `subjectRef` generation services, as well as key rotation errors.

For incidents where PII leaks into logs, stop the emission source first, identify every destination that received records, restrict access, assess impact, and remediate copies under incident response procedures. **Fixing a regex for new logs alone will not remove data already stored in indexes, archives, dashboards, or alerts.**

## 8. Practical scenario

A development team supports a customer care service. When updating profiles, they log `customerId`, email, phone number, and the request body for debugging convenience. Data is sent from the service to an APM vendor for 90 days, and the entire engineering team has CSV export permissions.

New requirement: they must still be able to look up profile update errors for a specific request and investigate repeated failures for the same account within an approved scope.

**Implementation plan:**

1. Switch free-form messages to structured events: `profile.update`, `result`, `errorCode`, `service`, `timestamp`, `requestId`; drop email, phone number, and request body.
2. Use `requestId` to link processing steps of a single request. Add a scoped HMAC `subjectRef` only when multi-request investigation requires a linked identity and has an appropriate processing basis.
3. Configure sanitizers at the logger and collector; verify APM does not automatically capture URLs, request bodies, headers, or span attributes containing personal data.
4. Restrict `subjectRef` search permissions and data export permissions; enforce separate authorization for mapping back to real accounts.
5. Re-evaluate whether 90-day retention aligns with purpose, obligations, and risk level; apply policy-based TTLs to indexes, exports, and backups.
6. Test with canaries and audit existing logs, since code changes protect only events emitted from deployment onward.

After the changes, the team can still trace requests and classify errors using event codes, error codes, traces, and controlled identifiers while reducing the chance of exposing personal information when logs are accessed, shared, or retained too long.

## 9. Service implementation checklist

- [ ] Every log event and field has a clear operational/security purpose; unnecessary identifiers have been removed.
- [ ] Rules exist classifying direct identifiers, indirect identifiers, credentials, and sensitive data in free-form content.
- [ ] Structured logs enforce an allowlist; `request`, `response`, `user`, bodies, headers, or exceptions are never arbitrarily serialized.
- [ ] Passwords, authentication tokens, keys, session cookies, and recovery codes are completely redacted.
- [ ] URLs are handled using route templates; query strings, dynamic paths, trace baggage, and metric labels do not leak identifiers.
- [ ] If `subjectRef` is used, purpose, scope, algorithm, key version, lookup permissions, retention, and rotation strategy are documented.
- [ ] Log forwarding channels and storage destinations are protected; dashboards, alerts, and exports adhere to least privilege.
- [ ] Data is retained strictly for the defined period; deletion procedures, archives, backups, data subject requests, and impact assessments have been addressed.
- [ ] Canary tests cover loggers, gateways, collectors, indexes, APM, and alert notifications.
- [ ] Procedures exist for handling discoveries of historical or new logs containing personal data outside intended purpose.

## 10. Key takeaways

**Masking identifiers in logs begins with the decision not to record unnecessary data.** When events still must be correlated, prefer `requestId` for individual requests; use keyed tokens/HMAC for subject-level correlation only when there is a specific purpose and keys, scope, and access permissions can be protected. Partial masking or hashing identifiers does not automatically render data anonymous.

A privacy-respecting log design must be controlled **from event generation, through collectors, storage, dashboards, alerts, and sharing, to deletion**. This approach directly connects monitoring operations to the goals of the SECURITY_DATA_PROTECTION_PRIVACY module: minimal collection, transparency, sharing governance, retention, and fulfilling data subject rights across the entire lifecycle.
