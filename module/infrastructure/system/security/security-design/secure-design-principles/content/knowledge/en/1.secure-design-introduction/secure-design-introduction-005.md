# Relationship Between Confidentiality, Integrity, and Availability

When designing a secure system, the question is not just "is the data encrypted?", but also "who can use the data, is the data trustworthy, and is the service available when needed?" These three questions correspond to **confidentiality, integrity, and availability**, commonly called the **CIA triad**.

In secure design, CIA represents three goals that must be considered **together** when choosing an architecture, partitioning permissions, establishing trust boundaries, handling errors, and operating the system. A solution may protect one goal well while introducing risk to another. Good design identifies those interactions and addresses them deliberately.

## 1. Understanding Each CIA Attribute

| Attribute | Design Question | Violation Examples | Common Controls |
|---|---|---|---|
| **Confidentiality** | Who is permitted to see which information, and under what circumstances? | User A reads B's profile, tokens, or orders; data leaks through logs or backups. | Authentication, per-resource authorization, least privilege, encryption in transit/at rest, key and secret management, limiting sensitive logging. |
| **Integrity** | How do we ensure data and actions remain accurate, complete, from a valid source, and free from unauthorized modification? | Transfer amount altered, order recorded twice, permission config modified outside process. | Input validation, write authorization, database constraints, atomic transactions, version control, signatures/MACs when source authenticity is needed, audit trails. |
| **Availability** | Can legitimate users access the right functionality within agreed times and conditions? | Service outage from DDoS, authentication dependency failure, unrecoverable database. | Redundancy, rate/load limiting, congestion control, timeouts, circuit breakers, monitoring, backups, and recovery drills. |

All three attributes must be tied to **specific assets, operations, and subjects**. For example, a public brochure page barely needs content confidentiality, yet integrity still matters because altered content could redirect visitors to a phishing site. Conversely, medical records require high confidentiality while also needing timely access during emergencies.

Key distinctions to keep in mind:

- **Confidentiality** does not equal "HTTPS is enabled": data can still leak through an API with broken authorization, application logs, overly broad access rights, or backups.
- **Integrity** is not just "no bits changed in a file." A technically valid operation that violates business rules—such as recording a payment twice—also breaks business integrity. A standalone hash can detect tampering if the reference value is protected, but it does not prove who created the data.
- **Availability** does not mean every request must be processed. A system must serve **legitimate users and valid operations** at the defined service level; denying unauthorized access remains the correct behavior.

## 2. Why Must CIA Be Designed Together?

### 2.1. An Incident Can Cascade from One Attribute to Another

Consider an account management system:

1. An attacker modifies the authorization configuration: configuration **integrity** is broken.
2. The misconfiguration allows reading other customers' data: **confidentiality** is compromised.
3. The attacker proceeds to delete data or overload the service: **availability** degrades.

The reverse also happens: when a service is overloaded, a transaction may time out after committing successfully. If the client retries and the system does not handle duplicate requests safely, poor availability leads to an integrity failure (double-debiting).

Therefore, incidents should not be evaluated solely under a single label like "data leak," "corrupted data," or "outage." Examine the **cause-and-effect chain** and the affected assets.

### 2.2. A Control Can Help Multiple Goals While Creating Trade-Offs

| Design Decision | Primary Benefit | Risk or Trade-off | How to Balance |
|---|---|---|---|
| TLS connection and sensitive data encryption | Reduces risk of data exposure; when using suitable authenticated encryption, also detects tampering in transit. | Certificate, key, or KMS failures can disrupt access. | Manage certificate/key lifecycles, add redundancy for critical components, test recovery; never disable certificate checks to "fix" an incident. |
| Strong authentication and fine-grained authorization | Prevents unauthorized reads/writes, supporting confidentiality and integrity. | Legitimate users can be locked out if the identity service fails or policies are too strict. | Design identity system availability, clear error handling, secure account recovery; restrict exception privileges. |
| Data replication, caching, standby regions | Reduces downtime, improves fault tolerance. | Additional copies expand the attack surface; caches or replicas can lag behind updates. | Encrypt and control access to every copy; define where stale reads are acceptable and where authoritative state is required. |
| Rate limiting and blocking anomalous traffic | Prevents abuse, preserving resources for valid requests. | False positives may reject real customers. | Partition load budgets per user/API route, tune thresholds from telemetry, provide handling for exceeded limits. |
| Atomic transactions and data constraints | Prevents partial writes, wrong balances, or inconsistent state. | May reduce throughput and increase latency; losing access to the authoritative writer pauses critical actions. | Keep transaction scopes tight; use queues and reconciliation where appropriate; specify which operations can safely proceed. |

**There is no fixed CIA priority order for all systems.** Decisions depend on the impact of information disclosure, incorrect data modifications, or service disruption. What must remain constant are minimum safety constraints—for instance, never opening read access to sensitive data just because the authorization service is experiencing errors.

### 2.3. "Fail Securely" Directly Impacts Availability

Suppose a money-transfer API must consult an authorization service before debiting an account:

- If the result is **DENY**, the API rejects the request.
- If the authorization service **does not respond**, the API cannot conclude the request is permitted. The safe default is **not to execute the transfer** and return an appropriate transient error, such as HTTP 503.
- To reduce the impact on **availability**, the architecture needs redundancy, reasonable timeouts, dependency health monitoring, and a recovery plan for the authorization service.

This is the difference between **failing securely** and **trying to stay up by dropping controls**. A system can intentionally degrade functionality: serving public content with controlled freshness while pausing sensitive operations. Emergency access (*break-glass*) mechanisms are appropriate only when pre-designed with strict permissions, activation conditions, monitoring, and auditing—never "allow all requests on error."

## 3. Embedding CIA into Architecture and Trust Boundaries

Consider a simple money-transfer API:

```mermaid
flowchart LR
    U["Client app"] -->|"TLS"| G["API Gateway"]
    G --> S["Transfer service"]
    S -->|"permission check"| P["Identity / policy service"]
    S -->|"transaction"| DB[("Database")]
    DB -->|"protected backup"| BK[("Backup store")]
```

Each arrow crosses a zone with a different trust level. A **trust boundary** is where data, identity, or privilege moves from one control scope to another. Exact boundary locations also depend on network deployment, processes, service accounts, and storage.

| Boundary or Component | Confidentiality | Integrity | Availability |
|---|---|---|---|
| Client → API Gateway | TLS, keep tokens out of URLs/logs, authenticate identity. | Prevent request forgery, validate input at entry point. | Limit request size/rate, congestion protection and timeouts. |
| Gateway → Application Service | Authenticate service calls, restrict internal access, do not implicitly trust client-sent headers. | Re-verify resource-level permissions and business rules in the responsible service. | Connection limits, overload control, fault isolation between services. |
| Service → Database | Least-privilege DB account, tenant-scoped queries, appropriate encryption. | Transactions, UNIQUE/CHECK/FOREIGN KEY constraints, concurrency protection. | Backups, latency monitoring, recovery, controlled failover. |
| Data → Backup/Replica | Encryption, limit who can decrypt and download. | Verify copy consistency, protect from unauthorized modification/deletion. | Periodically test **real restores**, set RPO/RTO targets and verify compliance. |

To minimize attack surface, restrict unnecessary public APIs, admin permissions, network ports, and data copies. However, **reducing attack surface must not eliminate required recovery paths**: backups, emergency accounts, and monitoring mechanisms still need proper design, access control, and testing.

Secure design principles support all three CIA attributes:

- **Least privilege:** users, processes, and service accounts can only perform necessary operations on the right resources for the needed duration.
- **Secure defaults:** new resources are not automatically public; write permissions, data export, or bypassing checks must be explicitly granted.
- **Defense in depth:** the gateway filters input, the application checks permissions and business rules, and the database enforces constraints; one layer failing does not automatically invalidate the others.
- **Fail securely:** errors in authentication, authorization, or integrity checks do not turn into default access; return controlled errors and avoid leaking internal details.
- **Separation of duties and auditability:** restrict anyone from both granting themselves permissions and altering financial data; log key events with enough trace detail without putting secrets in logs.

## 4. End-to-End Example: Designing a Money Transfer Operation

Business requirement: a customer transfers 500,000 VND from account A to B via an API. The user may tap the "Transfer" button again when the network is unstable.

**CIA goals by action:**

- **C:** only authorized individuals view account balances, account details, and corresponding transaction history.
- **I:** source account, destination account, or amount cannot be altered outside the authorized request; no double-debiting; total amounts must be accounted for accurately.
- **A:** valid requests are accepted, return a clear result or allow looking up the outcome after a network error; the system can recover without duplicating transactions.

An illustrative design-level processing flow:

```text
POST /transfers (sender, source_account, dest_account, amount, idempotency_key)

1. Authenticate sender; invalid -> 401.
2. Check debit permission on source_account.
   DENY -> 403; indeterminate permission -> 503, do not debit.
3. Validate input data and business rules (amount, limits,
   account status, tenant scope, unauthorized request protections).
4. Within a database transaction:
   - Look up unique key (sender, idempotency_key).
   - If already processed: compare request payload fingerprint;
     different payload -> 409; identical -> return stored result.
   - Check balance condition and update with concurrency protection.
   - Atomically record debit, credit, and business outcome.
   - Write event to outbox for publishing after transaction commit.
5. Return result; if the client loses the response, query again by
   idempotency_key or transaction ID instead of creating a new transfer.
```

This is an **illustrative model**, not runnable code. In implementation, you must explicitly address concurrent duplicate requests in flight, post-commit failures, result access permissions, and idempotency key lifecycles. If transfers span **multiple independent systems or organizations**, a single database transaction cannot guarantee cross-system atomicity; intermediate states, reliable messaging, and reconciliation/compensation must be designed.

Analyzing the effect of each decision:

| Decision | CIA Protected | If Missing |
|---|---|---|
| Check permissions on the **specific source account**, not just a general role | C, I | A logged-in user can view or transfer money from another account (IDOR/BOLA). |
| Balance constraints and atomic updates | I | Two concurrent requests can create an incorrect balance or inconsistent debits. |
| Idempotency key bound to identity and payload | I, A | User retries after timeout cause duplicate transfers; or a key is reused with different contents. |
| Transactional outbox and idempotent event handling | I, A | Money transfers but the event is lost; or duplicate notifications cause downstream systems to record twice. |
| Redact/mask sensitive data in logs | C | API is secure, yet account numbers, tokens, or personal data leak through observability systems. |
| Redundancy for authorization, monitoring, and recovery | A, supports C/I | Authorization outages disrupt valid transactions; operators feel tempted to disable controls. |

Note: **integrity is not identical to immediate consistency across all copies**. Some features only require data to converge accurately over time, such as view counters. For balances used to authorize withdrawals, reading stale data unchecked can lead to incorrect business decisions. Clearly specify which data may lag and which requires authoritative state.

## 5. How to Choose When Goals Conflict

Evaluate based on the **impact of each violation type**, applicable regulations, residual risk, and operational needs:

| Context | What Matters Most | Reasonable Architectural Choice |
|---|---|---|
| Public documentation website | Confidentiality of public content is low; accuracy and accessibility matter. | Use CDNs and broad caching; tightly control publishing workflows and anti-tampering measures. |
| Payment system | Both customer data and balances must be protected; a wrong transaction is worse than waiting a few seconds. | Never skip authorization on error; atomic updates, idempotency, reconciliation; raise availability via redundancy and recovery. |
| Emergency medical records system | Patient data is confidential; treatment data must be accurate and accessible in time. | Role/context-based authorization; if emergency access exists, it must be pre-defined, scope-limited, logged, and reviewed after use. |

A five-step process can be applied to each decision:

1. **Identify assets and operations:** which data, who reads/writes, which business process does the service support?
2. **Assess C/I/A impact:** what happens if data leaks; how does corrupted data impact business; how long of an outage is unacceptable?
3. **Identify trust points and threat scenarios:** external calls, compromised internal service, lagging data replica, outage of key management or policy service.
4. **Compare options and residual risk:** preventive controls, operational cost, common failure modes, degradation conditions, and recovery methods.
5. **Tie decisions to metrics and tests:** do not merely write "high security" or "always available," state passing criteria and failure scenarios the system must withstand.

**Example of a testable requirement:** "If the authorization component does not respond, the transfer API makes no account changes, returns a transient error with a correlation ID, and upon recovery, retrying with the same key creates no extra transaction." This requirement tests C/I, error handling, and availability experience together.

## 6. Verifying CIA Throughout the Development Lifecycle

| Attribute | Sample Tests and Metrics |
|---|---|
| **Confidentiality** | Cross-user/cross-tenant access tests; inspect service account permissions; probe access to logs, backups, and object storage; verify TLS, key management, and no data leakage on error. Track unauthorized access detections and permission revocation time. |
| **Integrity** | Parameter-tampering/request-forgery tests; concurrent, retry, and replay tests; fault injection before/after commit; verify DB constraints, audit/outbox, and reconciliation. Track mismatched records, duplicate transactions, or integrity errors. |
| **Availability** | Load and congestion-control tests; simulate dependency/replica outages; backup–restore and failover drills; check timeouts and safe degradation. Measure via chosen SLI/SLO, latency, error rate, **RTO** (Recovery Time Objective), and **RPO** (Recovery Point Objective). |

A strong test scenario often combines multiple attributes: simulate a slow authorization service during peak load, then simultaneously verify that (1) unauthorized users still cannot transfer money, (2) the system creates no duplicate transactions, (3) errors are returned and monitored properly, and (4) once the dependency recovers, valid transactions can be retried safely.

## 7. Misconceptions to Avoid

- **"If it's encrypted, the data is safe."** Encryption does not replace per-resource authorization, business validation, key protection, or recovery plans. Distinguish encryption that only preserves confidentiality from mechanisms that also protect authenticity and integrity.
- **"Multiple replicas make the system both available and correct in every case."** Replicas can still be accidentally deleted together, encrypted by ransomware, or serve stale data. Recoverable backups are a different requirement from read/availability replicas.
- **"During an incident, just fail-open to increase availability."** Allowing sensitive operations when permissions cannot be verified can cause data leaks and unauthorized changes. Availability must be improved through fault-tolerant architecture, not by dropping security conditions.
- **"Consistency in the CAP theorem is the same as confidentiality in CIA."** No: the C in CAP refers to distributed data consistency models, whereas the C in CIA is confidentiality. During a network partition, pausing certain writes to preserve authoritative state relates to **business integrity** and **availability**, not equating the two C terms.
- **"Achieving one goal requires sacrificing the others."** Many controls help multiple goals at once: idempotent transactions keep data accurate despite network errors; load controls protect availability and curb abuse; layered defense reduces cascading failures.

## 8. Self-Review Questions Before Approving a Design

1. If an authenticated user alters an account ID in a request, which layer detects and denies it? Does this control protect C, I, or both?
2. If the authentication service or database stops responding mid-transaction, **which functions** can the system safely continue without bypassing permissions or corrupting data?
3. If the API times out right after committing a write, can the user retry without generating duplicate records?
4. If a backup or replica is stolen, is the data still confidential? If the primary copy is corrupted, does recovery preserve required business state?
5. Who is responsible for assessing and accepting residual risk when choosing stale caches, degraded modes, or emergency access?

**Conclusion:** Confidentiality, integrity, and availability are three complementary perspectives on the same architectural decision. In secure design, precisely define the data and operations being protected, analyze impacts across trust boundaries, apply least privilege, secure defaults, defense in depth, and fail-secure error handling. Then verify against realistic scenarios—especially when the system fails, comes under attack, or must recover.
