# Logging Callers, Mapped Identities, and Authorization Decisions

In certificate-based authentication systems, verifying a certificate only establishes that the connecting party holds a cryptographic identity accepted under policy. The system still must map that certificate to a principal, check what the principal is allowed to do, and record why the request was permitted or denied. During an incident, logging only the certificate name or "login succeeded" is insufficient to reconstruct what happened.

A useful audit trail must link **the caller**, **the mapped identity**, **the requested resource and action**, **the authorization decision**, and **the evidence and policy at decision time**. These links must remain consistent across an entire request, even when the request traverses multiple services or is processed asynchronously. At the same time, logs must be protected from tampering and must never expose private keys or authentication secrets.

This lesson presents logging and audit trail principles at a general security level, independent of programming language and deployment platform.

## 1. Why Is Complete Traceability Necessary?

In certificate authentication, a request typically passes through several steps:

1. The caller establishes a connection and presents a certificate.
2. The receiver verifies the chain, signature, validity period, purpose, and certificate status.
3. The system determines whether the caller controls the matching private key.
4. Certificate information is mapped to an internal principal.
5. Authorization policy evaluates principal, action, resource, and context.
6. The system permits or denies the request.
7. Downstream services may continue processing the request and make additional decisions.

If logs only record "mTLS succeeded," investigators cannot tell which certificate was used, which account it mapped to, which policy applied, or which permissions were granted. If logs only record "HTTP 403," it is similarly difficult to tell whether denial stemmed from the certificate, identity mapping, policy, or resource state.

Complete traceability enables:

- Investigating anomalous activity and identifying the actual caller.
- Proving which identity and policy backed an authorization decision.
- Detecting misconfigurations, wrong-tenant mappings, or out-of-purpose certificate usage.
- Tracking policy changes and their impact.
- Meeting auditing, compliance, and transaction traceability requirements.
- Distinguishing authentication errors, mapping errors, authorization errors, and business errors.

Logs must accurately reflect what the system verified at processing time. Never log a caller-submitted value as though it were a verified identity.

## 2. Distinguishing Caller, Certificate, Principal, and Business Identity

These concepts are related yet distinct:

| Concept | Meaning | Example |
| --- | --- | --- |
| Caller | The entity or connection sending the request at processing time. | A workload, device, user, or intermediary service. |
| Certificate | Cryptographic proof presented during the authentication session. | An X.509 certificate with SAN and public key. |
| Private key | Secret used to prove control of the matching key. | Workload key used in mTLS. |
| Mapped principal | Internal identity resolved by the system after verifying the certificate and applying mapping rules. | `principal-7812` belonging to tenant `org-042`. |
| Business identity | Person or object represented in the business domain. | Customer account, employee, or resource owner. |
| Delegated identity | Party acting on behalf of another subject. | Service processing a request on behalf of an authenticated user. |

A certificate may be renewed multiple times, so the same principal can associate with multiple certificates over time. Conversely, a single CA can issue certificates to many principals. Hence, never use serial number, CN, or issuer name alone as a long-term principal ID.

When logging events, record both the specific certificate identifier and the mapped principal. The certificate identifier pinpoints which credential was used; the principal links activity to a stable internal identity.

## 3. Data to Record at Each Stage

Not every event needs to carry every field. Log by stage and correlate events using stable correlation IDs.

### 3.1. Certificate Authentication Events

Authentication events should show which certificate was checked and the outcome. Useful fields include:

- Timestamp and session or request correlation ID.
- Caller identity from observed connection metadata, within policy bounds.
- Certificate fingerprint, verified issuer, serial number, and validity period.
- SAN type and identifier used during verification.
- Trust anchor or trust domain used for path validation.
- Outcomes of signature, chain, purpose, name, validity, and revocation checks.
- Proof of private key control outcome in the session.
- Denial reason if authentication fails.

It is unnecessary to store the full certificate in every log record. A fingerprint and key attributes generally suffice to reference the certificate in a controlled inventory. If full certificate copies must be stored for forensics, enforce appropriate retention and access controls.

### 3.2. Identity Mapping Events

Mapping events must clearly state which principal the verified information resolved to. Record:

- Verified issuer or trust domain.
- Identifier type used, such as DNS SAN, URI SAN, or device identifier.
- Normalized identifier value following the data type's exact rules.
- Organization ID, tenant, environment, and namespace.
- Selected Principal ID.
- Registry source or identity record providing the mapping relationship.
- Version or identifier of the mapping rule.
- Outcome: unique match, not found, ambiguous, or rejected.

Never record client-submitted tenant or principal values as mapping outcomes. If a request carries a declared tenant field, log it separately as unverified request data alongside the tenant resolved by the system from trusted sources.

### 3.3. Authorization Decision Events

Authorization events must answer who requested to do what, on which resource, in which context, and why the decision was made. Useful fields include:

| Field | Purpose |
| --- | --- |
| `decision_id` | Unique identifier for a single authorization decision. |
| `request_id` / `trace_id` | Links decision to the request and related services. |
| `subject_id` | Verified and mapped principal. |
| `actor_id` | Party directly performing the action, if different from subject. |
| `resource` | Target resource or object accessed. |
| `action` | Specific operation requested. |
| `tenant` / `environment` / `namespace` | Scope of subject and resource. |
| `effect` | Allow, deny, or intermediate result per policy model. |
| `policy_id` / `policy_version` | Policy applied. |
| `reason_code` | Structured reason for the decision. |
| `evaluated_at` | Evaluation timestamp. |
| `context` | Context attributes used, filtered of sensitive data. |

Never log only a free-form string like "allowed." Structured reason codes enable consistent aggregation, alerting, and auditing. Human-readable descriptions can supplement, but should never replace primary decision fields.

## 4. Correlating Events with Correlation IDs

A request may pass through a gateway, authentication service, mapping service, policy decision point, and business service. Each component may emit separate logs. Without correlation IDs, reconstructing records into one timeline is difficult and error-prone.

Use clearly scoped identifiers:

- **Connection/session ID:** identifies the network or TLS session.
- **Request ID:** identifies a single business request.
- **Trace ID:** links operations across multiple services.
- **Decision ID:** identifies a specific authorization decision.
- **Certificate fingerprint:** identifies the exact certificate used.
- **Principal ID:** identifies the mapped internal principal.

These IDs serve distinct purposes and should not be used interchangeably. One TLS session may carry many business requests; one request may trigger multiple decisions; one principal may appear across many sessions.

### 4.1. Generating and Propagating Correlation IDs

Correlation IDs should be generated or validated at trust boundaries. If the system accepts client-sent IDs, validate format, enforce length limits, and prevent values that spoof or pollute logs. External IDs can be retained as reference metadata while generating separate internal IDs to correlate events.

When forwarding requests between services, intermediaries must propagate correlation IDs within proper context. Never overwrite a trace ID established by another trust domain without clear linking rules. For asynchronous requests, embed correlation IDs inside job messages so downstream execution events still tie back to the original request.

### 4.2. Never Use Personal Data as Correlation IDs

Never use email addresses, usernames, phone numbers, or sensitive data as trace IDs. Random tokens or opaque technical identifiers reduce information leakage and avoid exposing identities across shared logging systems.

## 5. Recording the Trust Chain and Authentication Evidence

To explain why a certificate was accepted, records must reference the verified elements:

1. End-entity certificate and its fingerprint.
2. Issuer and constructed certificate chain.
3. Trust anchor or trust domain used.
4. Signature verification and CA constraint results.
5. Name or identifier matched against SAN.
6. Relevant Key Usage and Extended Key Usage.
7. Revocation status and status source, if checked.
8. Session proof-of-possession outcome, such as handshake signature verification.
9. Trust policy version and check timestamp.

Never log secrets to prove authentication occurred. Strictly avoid logging private keys, passphrases, decryption tokens, session secrets, or sensitive signed payload contents. When detailed evidence must be retained, reference a certificate inventory or access-restricted audit store.

## 6. Recording Explainable Authorization Decisions

A good decision record contains enough information for auditors to understand which policy applied and which data influenced the outcome.

Examples of structured reason codes:

| Illustrative Reason Code | Meaning |
| --- | --- |
| `IDENTITY_MAPPED` | Certificate mapped successfully to a unique principal. |
| `IDENTITY_NOT_FOUND` | No matching principal found in registry. |
| `IDENTITY_AMBIGUOUS` | Multiple mapping matches could not be safely disambiguated. |
| `TENANT_MISMATCH` | Subject and resource belong to incompatible tenant scopes. |
| `ENVIRONMENT_MISMATCH` | Identity is not permitted to operate in the target environment. |
| `ACTION_NOT_ALLOWED` | Policy does not allow the requested action. |
| `RESOURCE_SCOPE_DENIED` | Subject lacks permissions on the specific resource. |
| `CERTIFICATE_REVOKED` | Certificate revoked per verified status source. |
| `CERTIFICATE_PURPOSE_INVALID` | KU, EKU, or profile unsuitable for purpose. |
| `POLICY_UNAVAILABLE` | Unable to fetch or evaluate required policy. |

These are illustrative codes; organizations must define a stable, owned, versioned error-code dictionary. Never change the semantics of an existing code without version management, as doing so corrupts historical reporting.

### 6.1. Log Both Allow and Deny Decisions

Logs recording only denials miss evidence of successful access. Logs recording only allows miss probing, privilege testing, or misconfigurations. Record both types with appropriate detail and retention periods.

For allow decisions, record the policy and granted permission scope. For denials, record a specific reason sufficient for investigation without overly exposing internal details to the caller.

### 6.2. Distinguish Policy Denials from System Errors

A request may fail because the principal lacks permission, or because the policy decision point is unreachable, the registry failed, or revocation status could not be checked. These are distinct causes.

Never log every technical error as `ACCESS_DENIED` if doing so masks availability incidents or misconfigurations. Maintain separate statuses and reason codes for:

- Intentional policy denial.
- Identity verification failure.
- Principal mapping failure.
- Policy evaluation failure.
- Dependency failure or timeout.
- Internal error requiring investigation.

## 7. Callers Acting on Behalf of Another Subject

In multi-service architectures, a service may receive a user request and call another service on that user's behalf. Distinguish:

- **Actor:** the entity directly sending the request to the current service.
- **Subject:** the subject on whose behalf the action is performed, if any.
- **Original caller:** the party initiating the original request.
- **Delegation context:** evidence and scope authorizing the actor to act on behalf of the subject.

For instance, a user authenticates via certificate or another identity mechanism, and the API gateway calls an internal API using the gateway's own workload certificate. The target service sees the gateway's certificate at the mTLS layer, which does not prove the original user holds permission. If the gateway forwards user identity, that information must be bound by a trusted delegation mechanism with explicit scope and lifetime.

Logs at the target service should record both the gateway workload as actor and the verified original user as subject within the delegation context. Never log the original user as if they directly presented a certificate to the target service when that did not happen.

### 7.1. Preventing Spoofing of Forwarded Identities

Client-sent headers or fields like `X-User`, `tenant`, or `role` never serve as delegation proof. Trust boundaries must strip or overwrite untrusted external identity fields and construct authenticated contexts via internal mechanisms.

When a service forwards identity, record the issuer of the delegation information, the authenticated actor, the represented subject, action scope, and lifetime. Target services must verify authenticity and integrity of that context per policy.

### 7.2. Preserving the Trail Across Multiple Intermediary Layers

If a request passes through multiple proxies or services, preserve the link between the trace ID and the actor chain. Each service records its direct connection-layer authenticated peer and the application-layer delegated subject. This lets investigators tell which component connected directly and who the original business subject was.

## 8. Protecting Log Integrity and Provenance

Audit logs are valuable only if records can be trusted not to have been modified, deleted, or injected without authorization. A compromised process should not be able to alter its own access history without leaving traces.

Common measures:

- Ship events to a centralized collection system over authenticated, integrity-protected channels.
- Separate write, read, delete, and admin permissions on logs across distinct roles.
- Use append-only storage or tamper-resistant mechanisms commensurate with risk.
- Timestamp events from managed clock sources and note clock skew if relevant.
- Monitor for gaps, out-of-order sequences, or dropped event sources.
- Protect configurations and keys used to sign or authenticate logs.
- Audit all administrative operations, exports, and retention policy changes.

Hash chains, event signatures, or immutable storage increase tamper detection. However, they do not guarantee provenance if log signing keys are compromised or the collector itself can be manipulated. Key management, separation of duties, and independent auditing are required.

### 8.1. Time and Event Ordering

Accurate timestamps are critical when reconstructing authentication and authorization timelines. Systems must synchronize clocks, store timestamps in explicit formats, and avoid relying solely on local time without time zones.

In distributed systems, log arrival order may differ from actual event order due to network or queue latency. Record both event occurrence time and collection time, along with correlation IDs and local sequence details if needed. Never infer causal order solely from log ingestion time.

## 9. Protecting Privacy and Minimizing Sensitive Data

Recording sufficient evidence does not mean collecting everything. Authentication logs may contain user identifiers, device names, network addresses, tenants, resources, and access patterns. Over-collecting or over-retaining turns logs into a data leakage vector.

Data minimization principles:

- Log only fields necessary to explain and audit decisions.
- Prefer principal IDs or reference IDs over real names when full names are unnecessary.
- Never log private keys, passwords, tokens, session secrets, or secret authentication payloads.
- Mask or redact sensitive details in caller-facing error messages.
- Restrict log read access; operators should view only the scope needed for their duties.
- Set retention periods based on purpose, obligations, and risk; purge or anonymize afterward.
- Protect data exported to reports, analytics systems, and backups.

IP addresses or device identifiers may constitute sensitive data depending on the environment. Evaluate purpose and applicable regulations before logging or sharing them.

## 10. Example of an Auditable Event Chain

Suppose workload `inventory-agent` connects to a management service via mTLS and requests to read the status of a resource. A conceptual event sequence might look like:

```text
1. TLS_AUTHENTICATION
   trace_id: tr-8f31
   certificate_fingerprint: sha256:...
   issuer: Workload Issuing CA
   serial: 4201
   result: success

2. IDENTITY_MAPPING
   trace_id: tr-8f31
   certificate_fingerprint: sha256:...
   organization: org-042
   environment: production
   namespace: org-042/services
   principal_id: principal-7812
   result: unique_match

3. AUTHORIZATION_DECISION
   trace_id: tr-8f31
   decision_id: dec-91b2
   actor_id: principal-7812
   action: inventory.read
   resource: asset-550
   policy_version: inventory-policy-12
   effect: allow
   reason_code: ACTION_ALLOWED

4. RESOURCE_OPERATION
   trace_id: tr-8f31
   decision_id: dec-91b2
   result: success
```

This example shows one trace ID tying stages together; the certificate fingerprint identifies the exact credential; the principal ID identifies the internal identity; the decision ID links the decision to the resource operation. Illustrative values are not real credentials and exclude private keys.

If the same workload requests `inventory.delete` when policy allows only reading, the authorization event must record `effect: deny`, the policy version, and the appropriate reason code. The service must not merely log "TLS succeeded," since an authenticated connection does not imply the operation was authorized.

## 11. Logging in Asynchronous Systems

An accepted request may enqueue a job for deferred processing. At execution time, the worker may run under a different service account or at a later point.

To preserve traceability:

1. Attach request ID, trace ID, and decision ID to the job message in a controlled structure.
2. Record the actor that submitted the job and any delegated subject.
3. Record the policy version and permission scope at acceptance time.
4. At processing time, verify message integrity and provenance per system mechanisms.
5. Record the actual worker process identity, start/end timestamps, and outcome.
6. If permissions are re-evaluated at execution time, clearly log it as a new decision linked to the initial decision.

Never assume a prior authorization decision remains valid indefinitely. If a job executes after a significant delay, certificates, permissions, or resource states may have changed. Policy must define whether permissions are checked at submission, execution, or both.

## 12. Monitoring and Alerting from Audit Data

When events are well normalized and correlated, systems can detect anomalous behavior:

- A certificate used from unexpected locations or environments.
- A principal exhibiting repeated ambiguous mappings or namespace shifts.
- A tenant repeatedly requesting resources belonging to another tenant.
- A workload executing actions outside its behavioral profile or role.
- A revoked certificate continuing to appear in new requests.
- Sudden spikes in denial rates following a policy change.
- A service generating many allow decisions without corresponding business operations.
- An event source stopping log emission or exhibiting unusual gaps.

Alerts should match risk severity, context, and assigned owners. Never alert identically on every error; a policy service timeout differs fundamentally from a revoked certificate attempting to access sensitive resources.

## 13. Common Pitfalls

| Mistake | Consequence | Control |
| --- | --- | --- |
| Logging only "authentication succeeded" | Unknown which certificate, principal, or authorization decision applied. | Log authentication, mapping, and authorization events separately yet correlated. |
| Using CN or serial as principal ID | Certificates or principals may collide across CAs and tenants. | Record certificate identifier and stable principal ID in separate contexts. |
| Trusting client-supplied tenant | Logs and decisions may misattribute organizations. | Log requested values separately from trusted-source verified tenants. |
| Omitting policy version | Unable to reconstruct why a historical decision was made. | Log policy ID/version and evaluation timestamp. |
| Logging only allow decisions | Misses probing behavior and denial failures. | Log allows, denies, and system errors with distinct reason codes. |
| Merging actor and subject | Loses visibility into who called directly vs. who was represented. | Log actor, subject, and delegation context separately. |
| Failing to propagate trace IDs across services | Cannot correlate events of the same request. | Maintain controlled correlation IDs across the entire processing flow. |
| Allowing processes to edit their own logs | Attackers can erase or alter trails. | Centralize collection, separate permissions, and protect integrity. |
| Logging keys or tokens | Creates additional secret leakage vectors. | Log metadata only and filter sensitive data. |
| Retaining logs too long or too broadly | Increases privacy breach exposure. | Minimize data, restrict access, and enforce retention limits. |
| Failing to distinguish system errors from denies | Masks policy or availability incidents. | Use separate statuses and reason codes for each error class. |

## 14. Audit Trail Design Checklist

Before putting certificate-based authentication and authorization into production, confirm:

1. Authentication events record the specific certificate, issuer, verification outcomes, and key-control proof.
2. Mapping events record principal, organization, environment, namespace, and authoritative registry source.
3. Decision events record subject, actor if applicable, action, resource, effect, reason code, and policy version.
4. Trace ID, request ID, and decision ID have clear scopes and link across services.
5. Client-submitted data is kept distinct from verified identity and context.
6. Delegation workflows separately record actor, subject, and delegation proof.
7. Allows, denies, and system errors are all logged appropriately.
8. Logs enforce integrity, provenance, accurate time, and event ordering protections.
9. Log write, read, delete, and admin rights are separated.
10. Private keys, tokens, passphrases, and session secrets are never logged.
11. Personal and sensitive data are minimized, access-restricted, and retention-bounded.
12. Asynchronous events preserve original request and decision context.
13. Monitoring covers ambiguous mappings, cross-tenant attempts, revoked certificates, and anomalous shifts.
14. Historical decisions can be reconstructed via logged IDs, policy versions, and data sources.

A trustworthy audit trail links certificate evidence to mapped principals and actual authorization decisions. Logging stages separately, enforcing controlled correlation IDs, recording policy versions, distinguishing actors from subjects, and protecting log integrity allow investigators to accurately reconstruct any request. By simultaneously minimizing sensitive data and restricting log access, systems can explain security decisions without creating another information leak vector.
