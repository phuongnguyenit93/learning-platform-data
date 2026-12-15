# Regulatory Evidence: Collecting and Protecting Token Security Compliance Evidence

## 1. Context and Objectives

An organization may have configured JWT validators, restricted scopes, set short access token lifetimes, rotated client secrets, and revoked refresh tokens properly. When internal auditors, customers, or assessors ask for proof that those controls work, the answer cannot merely be "the system is configured securely." The organization needs **regulatory evidence**: artifacts with sufficient provenance, scope, timestamps, and integrity for an assessor to verify independently.

In token security, evidence can include token issuance policies, issuer/resource server configurations, OAuth client inventories, authentication and token issuance logs, revocation events, test results, permission review histories, exception records, and incident remediation evidence. These artifacts must demonstrate both **control design** and **operating effectiveness** over the assessed period.

This lesson belongs to the **Compliance** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. Its contents connect to trust models and secure token lifecycles, distinguishing JWTs, opaque tokens, access tokens, and refresh tokens; OAuth 2.0/OIDC authentication and authorization; issuers, claims, scopes, audiences; storage, revocation, and protection against token theft or replay.

After this lesson, learners can:

1. Distinguish compliance requirements, internal controls, and evidence proving controls.
2. Build a mapping matrix between token control objectives and artifacts to collect.
3. Collect evidence for token issuance, verification, usage, refresh, rotation, and revocation.
4. Protect the integrity, provenance, timestamps, and access controls of evidence.
5. Minimize sensitive data inside logs and audit packages.
6. Prepare evidence packages that are traceable, samplable, and re-verifiable.

## 2. What Is Regulatory Evidence?

**Evidence** is information or an artifact used to support a conclusion about a control. For example, a policy stating that access tokens must have specific audiences is **design** evidence. Running validator configuration shows that the policy is **implemented**. Decision logs and test results during the assessment period show the control **operated**. A single screenshot rarely proves all three dimensions.

Separate four concepts:

| Concept | Question | Example in Token Security |
| --- | --- | --- |
| Requirement / obligation | What must the organization satisfy? | Restrict access, protect authentication info, keep audit logs per applicable requirements. |
| Control objective | What is the desired security outcome? | Only resource servers matching the audience accept access tokens. |
| Control activity | What do systems/people execute? | The JWT validator checks issuer, signature, audience, expiry, and scope. |
| Evidence | Which artifacts can be inspected? | Validator config, decision logs, test cases, and execution results within the period. |

Evidence alone does not make an organization compliant. It helps prove that a specific control is designed, implemented, and operating. If the control does not exist or is ineffective, generating more reports cannot close that gap.

### 2.1. Design Evidence and Operating Evidence

- **Design evidence:** policies, architecture, threat models, configuration standards, owner assignments, authorization criteria, and runbooks.
- **Implementation evidence:** actual configuration, client registrations, policy versions, deployment records, secret manager policies, and trust configurations.
- **Operating evidence:** logs, metrics, reviews, approvals, tickets, test results, rotation/revocation events, and alert-handling records.
- **Exception/remediation evidence:** approved exceptions, justification, scope, expiration date, compensating controls, owner, and exception closure evidence.

A control may have strong design evidence yet lack operating evidence. For instance, a policy may require reviewing OAuth clients quarterly, without any list of reviewed clients, reviewers, dates, or decisions. In that case, you cannot conclude the access review control operated based on the policy alone.

## 3. Defining Assessment Scope and Criteria

Before collecting evidence, pinpoint the exact systems, environments, services, token types, time period, and control objectives in scope. Otherwise, evidence is easily pulled from test environments while conclusions apply to production, or pulled from one issuer while omitting another.

### 3.1. Token Security Scope

Scope inventories commonly clarify:

- Authorization servers / identity providers and trusted issuers.
- OAuth/OIDC clients, service accounts, workload identities, and confidential clients.
- Resource servers / API gateways accepting access tokens.
- JWTs and opaque tokens; access tokens, refresh tokens, ID tokens, and client assertions.
- Token exchange, delegation, service-to-service calls, and asynchronous jobs.
- Secret managers, KMS/HSM, JWKS endpoints, certificate authorities, and trust stores.
- Log pipelines, SIEM, audit stores, monitoring, backups, and incident response processes.
- Production, staging, development environments, and relevant regions.

### 3.2. Assessment Period and Sampling

An assessment period may be a month, quarter, year, or range specified by contract or control framework. Evidence must represent that exact period. Current configuration does not prove that configuration existed throughout the entire period; change history or point-in-time snapshots are required.

When sampling, document:

1. The population to sample from—for example, all production OAuth clients.
2. Source generating the population and extraction timestamp.
3. Sampling methodology and selection criteria.
4. Sample count, exceptions, and rationale.
5. Performer, reviewer, and completion timestamp.

Never claim a sample is statistically representative without an appropriate sampling method. If using risk-based sampling (admin clients, sensitive-scope clients, expiring credentials), explicitly document it as risk-based sampling.

## 4. Mapping Control Objectives to Evidence

A **control evidence matrix** links requirements, activities, and supporting artifacts. The example below is a design template; each organization must tailor it to its applicable legal, contractual, and architectural context.

| Control Objective | Token Security Activity | Collectible Evidence | Owner |
| --- | --- | --- | --- |
| Only approved clients/workloads obtain tokens | Client registration, client authentication, approval | Client inventory, registration export, approval records, auth method config | IAM / Platform |
| Tokens used only on intended APIs | Audience/resource validation | Validator config, API policy, positive/negative test reports | API owner |
| Tokens grant only required permissions | Scope/role mapping and least privilege | Scope catalog, client grants, access reviews, authorization tests | IAM / Application owner |
| Tokens have bounded lifetimes | TTL, `exp`, `nbf`, refresh policy | Issuer policy, redacted claim samples, expiry tests, configuration history | IAM |
| Revoked tokens cannot keep refreshing | Revocation and refresh-token rotation | Revocation events, negative refresh tests, token-family state per policy | IAM / Security |
| Secrets and private keys are protected | Secret manager, KMS/HSM, access control | IAM policies, secret access audits, key inventory, rotation records | Platform / Security |
| Authentication decisions are traceable | Security logging and monitoring | Event schemas, redacted log samples, SIEM queries, alerts/tickets | SOC / Platform |
| Exceptions are governed | Risk acceptance and compensating controls | Exception register, approvals, expiry dates, remediation evidence | Risk owner |
| Permissions are reviewed periodically | Access/client reviews | Review population, reviewers, decisions, removal tickets | IAM / System owner |

### 4.1. Example Control Record

Each control should have a stable ID and clear description:

~~~yaml
control_id: TOKEN-AUTH-004
objective: Resource server accepts only access tokens with trusted issuer and audience
scope:
  environments:
    - production
  systems:
    - orders-api
  issuers:
    - corporate-identity-provider
implementation:
  owner: platform-security
  validator_policy: jwt-resource-server-v3
  required_checks:
    - signature
    - issuer
    - audience
    - expiration
    - token_profile
operating_frequency: continuous
evidence_refs:
  - evidence://TOKEN-AUTH-004/config/2026-Q4
  - evidence://TOKEN-AUTH-004/tests/2026-Q4
reviewed_at: 2026-11-20T08:00:00Z
~~~

This is illustrative metadata, not a standard schema for a specific audit framework. Never put raw tokens, client secrets, private keys, or personal data into control records. Evidence references should point to an access-controlled repository.

## 5. Evidence for Token Issuance and Verification

### 5.1. Authorization Server and Issuer

To prove an issuer only mints tokens per policy:

- Architecture documentation identifying issuers, authorization servers, resource owners, clients, and resource servers.
- Permitted grant types configured per client.
- Client authentication methods and grant-issuance policies.
- TTL, signing algorithm, key management, and rotation configurations.
- Scope/resource/audience catalog and API mappings.
- Approval records for new clients, sensitive clients, or permission changes.
- Configuration change and deployment history across the assessment period.

Do not export current configuration alone. Prove that the configuration belonged to the right environment and evaluation timeframe; if policy changed mid-period, retain corresponding versions and approvals.

### 5.2. JWT Validation

Evidence for a resource server verifying JWTs may include:

1. Issuer allowlist and JWKS/key source configuration.
2. Allowed signing algorithms configuration; never trust an algorithm merely because a token header declares it.
3. Configuration checking signature, `iss`, `aud`, `exp`, `nbf`, token type/profile, and required claims.
4. Scope/role checks alongside business permissions on resources.
5. Test results with valid tokens and invalid signatures, wrong issuers, wrong audiences, expired tokens, or insufficient scopes.
6. Validator change history and deployment records.

A decoded JWT payload is not evidence of a valid token. If including sample tokens in an audit package, use only synthetic tokens or redacted payloads alongside source and verification descriptions; never store usable bearer tokens.

### 5.3. Opaque Tokens and Introspection

For opaque access tokens, evidence usually focuses on:

- Introspection endpoint and client authentication between resource servers and the authorization server.
- Policy handling `active`, `scope`, `aud`, `exp`, and returned attributes.
- Timeouts, cache TTLs, fail-closed behavior, and error handling.
- Tests with active, inactive, expired, revoked tokens, and introspection service unavailability.
- Metrics on introspection errors, cache age, and propagation lag.

Never store raw opaque tokens in logs or reports. An opaque string cannot be verified by parsing; rely on the introspection contract and resource server behavior.

## 6. Evidence for Access, Refresh, and ID Tokens

Different tokens serve different purposes, so their evidence differs:

| Token | Key Evidence Needed | Mistakes to Avoid |
| --- | --- | --- |
| Access token | Audience, scope, TTL, validator, resource-server decisions | Including still-valid sample access tokens in audit files. |
| Refresh token | Client binding, storage, rotation, reuse detection, revocation | Treating refresh tokens like access tokens or shared secrets. |
| ID token | OIDC client, `iss`, `aud`, `nonce`, signature, and flow authentication context | Using ID tokens to call business APIs. |
| Client assertion | Client auth method, signing key, `iss`, `sub`, `aud`, `exp`, `jti` per profile | Logging raw assertions or reusing old assertions. |
| Delegation/exchanged token | Subject, actor, target audience, scope, and STS policy | Checking only token validity without verifying actor is allowed to act for subject. |

Evidence can include policies, configurations, audit events, and test reports. Real credentials do not need to be retained to prove lifecycles; reference IDs, states, timestamps, owners, and test outcomes usually suffice.

## 7. Evidence for Secret, Key, and Certificate Lifecycles

Token security depends on signing keys and OAuth client credentials. Records must show who can create, read, use, rotate, and revoke credentials.

### 7.1. Client Secrets

Evidence:

- Client list, owners, and secret references/versions.
- Secret manager policies restricting read access by workload/role.
- Audit logs for secret creation, reading, updating, and disabling.
- Rotation schedules, change approvals, and deployment records.
- Tests confirming old secrets are rejected after revocation.
- Proof that secrets are absent from repositories, images, logs, or CI artifacts per executed scans.

Do not export secret values. Secret references/versions and states are typically sufficient for reconciliation.

### 7.2. Signing Keys / JWKS

Evidence:

- Key inventory with key ID (`kid`), algorithm, purpose, owner, status, and expiration.
- KMS/HSM access policies and audits.
- Procedures for key creation, public key publication, overlap, rollover, and retiring old keys.
- Point-in-time JWKS snapshots without private keys.
- Tests verifying new tokens with new keys and handling of old keys during overlap.
- Alerts when keys near expiration or undergo unscheduled changes.

Never put private keys, seeds, or HSM exports into evidence packages. Public JWKS is not secret, yet provenance and timestamps must be preserved to prove it originated from the trusted issuer.

### 7.3. mTLS Certificates

Evidence:

- Certificate inventory: serial number, issuer, subject/SAN, EKU, validity, and owner.
- CA/trust store configurations.
- Issuance, distribution, renewal, and revocation workflows.
- TLS/client-auth test results.
- CRL/OCSP or trust-store update evidence if used.
- Checks for certificate-bound access tokens where the architecture applies RFC 8705.

Never store private keys in reports. Certificate fingerprints and serial numbers are usually better suited for event correlation.

## 8. Evidence for Revocation and Incident Response

Token revocation is a critical control when users logout, consent is withdrawn, clients are compromised, or credentials leak. Evidence must show that revocation requests are accepted, state updates, and relevant components respond within committed timeframes.

### 8.1. Refresh Token Revocation

Collect:

1. Policies for refresh token lifetime, rotation, client binding, and reuse detection.
2. Audit events when clients call the revocation endpoint.
3. Endpoint outcomes per RFC 7009 (without raw tokens).
4. Negative tests proving revoked refresh tokens cannot mint new access tokens.
5. Token-family/session state or references if provided by the issuer.
6. Evidence of propagation across nodes in distributed systems.

HTTP 200 from RFC 7009 does not prove the submitted token was ever valid, as the endpoint is designed to avoid disclosing token state. Therefore, evidence must combine revocation calls with post-revocation usage tests.

### 8.2. Issued Access Tokens

Distinguish refresh token revocation from the state of existing access tokens. Offline-verified JWTs may still be accepted until `exp` without denylists, grant/session checks, or supplementary revocation mechanisms. Opaque tokens via introspection can reflect `active=false`, though caching can introduce delay.

Evidence must describe the system's mechanism accurately:

- Which token is revoked (refresh token, access token, grant, session, or client credential).
- How resource servers check status.
- Committed propagation/caching timeframes.
- Tests measuring when resource servers begin rejecting.
- Risk decisions under which old tokens remain accepted until expiration.

Never state "logout immediately invalidates all tokens" if the architecture does not prove that behavior.

### 8.3. Incident Evidence

When tokens or secrets leak, evidence may include the incident timeline, alerts, affected clients/issuers, credential versions, anomalous token issuance, revocation events, containment, remediation, and post-incident review. Use pseudonymized subject references or IDs where possible. Never attach bearer tokens, refresh tokens, or private keys to incident tickets.

## 9. Audit Logging and Event Schemas

Audit logs must answer: **who or which workload performed the action, what action, on which resource, when, with what outcome, and under which policy?** Logs must suffice for investigation without becoming a credential store.

### 9.1. Useful Events

| Event | Fields to Record |
| --- | --- |
| `client.authentication` | client ID, auth method, credential/key reference, result, reason code, timestamp |
| `token.issued` | issuer ID, client ID, grant type, audience/resource, granted scope, expiry, token reference |
| `token.validation` | resource server, issuer, audience check, scope decision, result, reason code |
| `token.introspection` | resource server client ID, active result, latency, cache hit/miss |
| `token.exchanged` | subject reference, actor/client ID, target audience, scope, policy decision |
| `token.revoked` | token type, grant/session reference, revocation result, propagation state |
| `client.credential.rotated` | client ID, credential version, auth method, change ID, actor, timestamp |
| `access.review.completed` | population reference, reviewer, review period, decisions, and remediation references |

### 9.2. Minimized Audit Event Example

~~~json
{
  "event_id": "evt-7f21",
  "event_type": "token.validation",
  "occurred_at": "2026-11-23T10:30:00Z",
  "issuer_id": "corporate-idp",
  "resource_server": "orders-api",
  "client_id": "web-portal",
  "subject_ref": "subj-9a3c",
  "audience_check": "passed",
  "scope_decision": "orders:read",
  "token_reference": "hmac-ref-71b2",
  "policy_version": "jwt-validator-v3",
  "result": "allowed",
  "correlation_id": "trace-5b12"
}
~~~

This is an illustrative schema. `subject_ref` and `token_reference` must be generated via appropriate protective mechanisms, avoiding plain hashes over guessable IDs. Never include `Authorization`, raw JWTs, refresh tokens, client secrets, private keys, DPoP proofs, or full claims in events.

### 9.3. Time Synchronization and Event Ordering

Audit events should carry UTC timestamps, originating producer, unique event ID, and correlation ID. System time synchronization helps construct timelines; if nodes have clock skew, record offsets or time-source metadata where possible. Do not infer causal order solely from timestamps when event buses can delay delivery; use sequence/trace/correlation metadata to link events.

## 10. Integrity, Provenance, and Chain of Custody

Evidence has value when assessors can verify where it came from, when it was collected, who accessed/edited it, and whether it was altered after creation.

### 10.1. Evidence Quality Attributes

| Attribute | How to Demonstrate |
| --- | --- |
| Authenticity | Defined source system, collector identity, export metadata, and approvals. |
| Integrity | Hashes/checksums, signatures, or storage immutability; re-verified upon receipt and review. |
| Completeness | Query scope, population count, time range, pagination/retention status, and record count. |
| Accuracy | Cross-checked against authoritative sources, deployed configs, and independent tests. |
| Timeliness | UTC timestamps, extraction time, assessment period, and log ingestion lag. |
| Reproducibility | Queries/scripts/versions, filters, parameters, and generation steps preserved. |
| Confidentiality | RBAC, encryption, redaction, retention, and evidence-access audits. |

### 10.2. Hashing and Immutable Storage

SHA-256 digests can be computed for exported evidence files and recorded in manifests or evidence management systems. Storage with versioning, retention locks/WORM, or digital signatures helps detect tampering. However:

- A hash only proves the current file matches the recorded hash; it does not prove the originating source is trustworthy.
- A hash does not prove the source data is complete or that queries were not mis-filtered.
- Hash creators and reviewers should be separated when risk levels warrant.
- Manifests/hashes themselves require protection and access auditing.

### 10.3. Chain of Custody

Record at minimum:

1. Evidence ID and artifact name.
2. Source system, environment, and collector account.
3. Query/filter or extraction method.
4. Start/end timestamps and export timestamp.
5. File hash, size, and format.
6. Creator, reviewer, handoffs, and access permissions.
7. Redactions/transformations applied.
8. Storage location, retention class, and expiration date.

When sharing evidence with auditors or third parties, record who received it, when, purpose, and access scope. Share only necessary artifacts; do not send full logs containing personal data if a redacted extract satisfies the control objective.

## 11. Protecting Personal Data and Secrets in Evidence

Audit evidence can contain subject IDs, IPs, client IDs, tenants, emails, device IDs, correlation IDs, and activity records. Collecting for compliance does not authorize keeping all data indefinitely.

### 11.1. Minimization Principles

- Never store raw access tokens, refresh tokens, ID tokens, or client assertions.
- Never store client secrets, private keys, HSM material, or DPoP proofs.
- Store only claims needed to prove decisions; pseudonymize subjects where possible.
- Never log full request/response bodies if only event metadata is required.
- Redact authorization headers across applications, proxies, APMs, SIEMs, and support tooling.
- Restrict evidence access by role and purpose; enable access auditing.
- Encrypt in transit and at rest; manage keys separately.
- Define retention, legal holds, and deletion processes per applicable obligations.

### 11.2. Retention and Deletion

No single retention period fits every evidence type. Durations depend on applicable regulations, contracts, industry, audit cycles, investigative requirements, privacy notices, and internal policies. Create retention schedules by data type:

| Evidence Type | Retention Questions |
| --- | --- |
| Security event logs | How long must they be kept, how long searchable online, and how long archived? |
| Token/secret lifecycle records | How long must metadata remain to prove rotation/revocation? |
| Access review records | Across how many review/audit cycles must they be kept? |
| Test reports | Until when must code/config versions, test runs, and remediation remain recorded? |
| Incident records | Are there legal holds or investigative/customer mandates? |
| Evidence containing personal data | Can it be pseudonymized, aggregated, or deleted once its purpose ends? |

When retention expires, securely delete per workflow and keep appropriate deletion proof. Never keep raw tokens in audit stores "just in case reconciliation is needed."

## 12. Reference Mapping to Frameworks and Regulations

The frameworks below help guide control mapping. This is a **reference mapping**, not a legal conclusion or claim that any evidence set automatically satisfies an entire framework. Applicable versions, scope, industry, contracts, and assessment outcomes must be confirmed by compliance/legal owners.

| Framework / Regulation | Topics Potentially Related to Token Security | Commonly Useful Evidence |
| --- | --- | --- |
| ISO/IEC 27001:2022 | Identity management, access control, authentication info, access rights, logging, monitoring, cryptography | Policies, IAM inventories, approvals/reviews, validator configs, key lifecycles, logs, monitoring, and test records |
| SOC 2 Trust Services Criteria | Logical access, authentication, authorization, logging, change management, monitoring, and incident response | Control descriptions, populations/samples, approvals, access reviews, change tickets, audit logs, incident/test evidence |
| NIST SP 800-53 Rev. 5 | Access Control (AC), Identification and Authentication (IA), Audit and Accountability (AU), System and Communications Protection (SC) | Control implementation statements, configs, access logs, key management, test results, and assessment findings |
| PCI DSS v4.0.1 | Access control, authentication, account management, logging/monitoring, and cryptographic protection within cardholder data environments | Account/client inventories, auth configs, privileged access reviews, log retention, key management, and test records |
| GDPR | Accountability, data protection by design, integrity/confidentiality, and security of processing where logs/evidence include personal data | Processing purposes, data minimization, access controls, retention schedules, incident records, and security measures |
| HIPAA Security Rule | Access control, audit controls, integrity, person/entity authentication, and transmission security where applicable to ePHI | Unique identities, access/audit logs, auth configs, integrity controls, TLS evidence, and review records |

### 12.1. Example Objective-Level Mapping

- **Identity and access:** prove OAuth clients have owners, approvals, purpose-matched permissions, and periodic reviews.
- **Authentication information:** prove secrets/private keys/certificates are stored securely, access-controlled, rotated, and revoked.
- **Secure authentication:** prove resource servers validate tokens for issuer, audience, signature, expiration, and token profile.
- **Audit and monitoring:** prove issuance, verification, exchange, revocation, and failure events are logged, alerted, and reviewed.
- **Cryptographic protection:** prove signing keys and TLS certificates are governed under lifecycle, algorithm, and trust policies.
- **Privacy/accountability:** prove logs/evidence are minimized, access-restricted, and retained/deleted by purpose.

To map a control to a specific clause, cross-check the official framework text and applicable scope. Never assign clause numbers based solely on topic names or sample mapping tables.

## 13. Process for Building an Evidence Package

A repeatable process can be broken into these steps:

1. **Scope:** lock down systems, environments, issuers, resource servers, assessment period, and control objectives.
2. **Map:** build the control evidence matrix, owners, data sources, frequencies, and retention.
3. **Collect:** extract from authoritative sources using a least-privilege collector account.
4. **Validate:** check record counts, time ranges, filters, environments, and completeness.
5. **Redact:** remove unnecessary tokens/secrets/PII and log transformations applied.
6. **Integrity:** generate hashes/manifests and store in a controlled vault.
7. **Review:** an independent reviewer checks samples, queries, outcomes, and exceptions.
8. **Remediate:** open findings/tickets for gaps with assigned owners and deadlines.
9. **Deliver:** provide only necessary artifacts to auditors, track access, and revoke access after the assessment period.

~~~mermaid
flowchart TD
    A[Scope and control objectives] --> B[Evidence matrix]
    B --> C[Collect from authoritative sources]
    C --> D[Validate completeness and time range]
    D --> E[Redact sensitive data]
    E --> F[Hash and store immutably]
    F --> G[Independent review]
    G --> H{Meets requirements?}
    H -->|No| I[Findings and remediation]
    I --> C
    H -->|Yes| J[Evidence package]
    J --> K[Auditor review and access tracking]
~~~

### 13.1. Suggested Package Structure

~~~text
evidence-package/
  manifest.json
  scope/
    system-boundary.md
    control-matrix.csv
  design/
    token-security-policy.pdf
    trust-architecture.pdf
  implementation/
    issuer-config-redacted.json
    resource-server-validator-redacted.yaml
    oauth-client-inventory.csv
    key-inventory.csv
  operation/
    token-lifecycle-events-redacted.jsonl
    access-review-records.pdf
    rotation-and-revocation-records.pdf
    monitoring-alert-samples.pdf
  testing/
    jwt-validation-test-report.pdf
    revocation-test-report.pdf
    clock-skew-test-report.pdf
  exceptions/
    exception-register.csv
  integrity/
    SHA256SUMS
    collection-log.json
~~~

Folder names and formats are suggestions only. Never export more data than auditors need. Links to an evidence vault can replace copying artifacts if access controls and retention are enforced.

### 13.2. Sample Evidence Manifest

~~~json
{
  "package_id": "token-security-2026-q4",
  "scope": {
    "environment": "production",
    "systems": ["orders-api", "identity-provider"],
    "period_start": "2026-10-01T00:00:00Z",
    "period_end": "2026-12-31T23:59:59Z"
  },
  "artifacts": [
    {
      "evidence_id": "TOKEN-AUTH-004-CONFIG",
      "path": "implementation/resource-server-validator-redacted.yaml",
      "source": "configuration-management",
      "collected_at": "2026-11-23T10:00:00Z",
      "sha256": "<sha256-of-exported-file>",
      "redacted": true,
      "review_status": "approved"
    }
  ]
}
~~~

Manifests should not contain credentials. Hashes must be computed on the exact artifact saved in the package; if redacted after hashing, compute a new hash for the redacted version and retain a record of the transformation per process.

## 14. Examples of Collecting Evidence and Audit Queries

A SIEM query can filter events by client ID, event type, time range, and result. Actual syntax depends on the platform; the example below shows only the logic:

~~~text
event_type IN (
  "client.authentication",
  "token.issued",
  "token.exchanged",
  "token.revoked"
)
AND environment = "production"
AND occurred_at >= "2026-10-01T00:00:00Z"
AND occurred_at <  "2027-01-01T00:00:00Z"
AND client_id IN approved_client_population
~~~

When exporting, attach:

- Query text/version and data source.
- Time range, timezone, and ingestion lag.
- Total record count, page count, and pagination status.
- Applied filters and the client population list.
- Export timestamp, collector identity, and file hash.
- Fields redacted or transformed.

If a query returns 0 records, do not automatically conclude there was no activity. Check whether the pipeline ingested events, whether filters match the schema, whether the client population was pulled accurately, and whether retention covers the assessment period.

### 14.1. Independent Reconciliation

To strengthen assurance, cross-check multiple sources:

- Client inventory from the authorization server against client lists in deployment/configuration management.
- Secret versions in the secret manager against version metadata in workloads.
- Token issuance events against client authentication events and workload deployments.
- Revocation events against negative refresh tests and introspection/resource-server behavior.
- Access review decisions against scope/role removal tickets and post-change client states.

Reconciliation does not require storing all raw data. Reference IDs, event IDs, and signed/reviewed reconciliation outcomes can be used.

## 15. Exceptions, Findings, and Remediation

Not every control is perfect at all times. If an unowned client, overly broad scope, missing log events, overdue secret, or out-of-SLO revocation propagation is found, record a finding rather than editing evidence to hide gaps.

An exception record should include:

| Field | Content |
| --- | --- |
| Exception ID | Unique identifier. |
| Control ID | Affected control. |
| System/environment | Specific scope. |
| Risk statement | Scenario and potential impact. |
| Root cause | Verified cause or investigation status. |
| Compensating controls | Active mitigating controls. |
| Owner/approver | Accountable owner and approver. |
| Expiry/review date | Expiration date or next review date. |
| Remediation ticket | Reference to remediation work. |
| Closure evidence | Test/config/log results proving closure. |

Exceptions must not exist indefinitely. Compensating controls must have measurable effectiveness and be reviewed. If credentials are exposed or show signs of abuse, incident response and containment may take precedence over standard remediation timelines.

## 16. Testing Evidence Quality

Evidence packages themselves must be tested. Use this test matrix:

| ID | Test | Expected Result |
| --- | --- | --- |
| EV-001 | Environment scope | Artifacts clearly indicate production/test without mixing them. |
| EV-002 | Assessment period | All logs/config snapshots match the target time range. |
| EV-003 | Provenance | Every artifact lists source system, collector, and collection timestamp. |
| EV-004 | Completeness | Population counts, pagination, and query filters are documented. |
| EV-005 | Integrity | Recomputed hashes match stored artifacts. |
| EV-006 | Access control | Only authorized reviewers/owners can access sensitive evidence. |
| EV-007 | Secret redaction | No raw access/refresh tokens, client secrets, or private keys present. |
| EV-008 | PII minimization | Subjects/emails/IPs appear only with clear purpose and proper access control. |
| EV-009 | JWT validation | Includes config and signature/issuer/audience/expiry/scope tests. |
| EV-010 | Opaque introspection | Includes evidence of active/inactive, cache, and timeout behavior. |
| EV-011 | Revocation | Includes revocation events and negative post-revocation tests. |
| EV-012 | Key lifecycle | Includes key inventory, approvals, rotation, and retirement evidence. |
| EV-013 | Client review | Populations, reviewers, decisions, and remediation are linked. |
| EV-014 | Change traceability | Config changes link to approvals, deployments, and tests. |
| EV-015 | Exception expiry | Exceptions include owners, approvers, and expiry/review dates. |
| EV-016 | Reproducibility | Queries/scripts/versions and reproduction steps are available. |
| EV-017 | Retention | Artifacts carry retention classes and appropriate deletion/renewal dates. |
| EV-018 | Chain of custody | Transfer, access, and review history are traceable. |
| EV-019 | Cross-source consistency | Inventories, logs, secret versions, and deployments match. |
| EV-020 | Auditor handoff | Recipients access only necessary artifacts for the necessary duration. |

## 17. Common Mistakes

| Mistake | Why It Fails | Remediation |
| --- | --- | --- |
| Providing only policies without operating evidence | Fails to prove controls operated during the period | Add logs, tests, reviews, and change records. |
| Using screenshots as sole evidence | Hard to prove provenance, scope, completeness, and timing | Export from authoritative sources with queries, metadata, and hashes. |
| Using current config to prove a full year | Fails to demonstrate change history | Retain versioned point-in-time config/deployment evidence. |
| Putting raw tokens in audit packages | Turns evidence stores into bearer credential caches | Redact; use non-reusable token references. |
| Hashing files and assuming evidence is trustworthy | Hashing does not prove source or completeness | Record source, collector, query, scope, and independent review. |
| Omitting queries/filters | Auditors cannot reproduce or evaluate samples | Save query versions, time ranges, populations, and record counts. |
| Mixing test and production | Results do not prove production controls | Label environments clearly and separate packages. |
| Checking only revocation endpoint HTTP 200 | Fails to prove tokens cannot be reused | Run negative refresh tests and verify downstream behavior per policy. |
| Not recording exceptions | Gaps are hidden without owners/remediation | Maintain an exception register with expirations and closure evidence. |
| Retaining logs indefinitely | Increases privacy and data exposure risks | Apply retention schedules, legal holds, and deletion evidence. |
| Sending raw full logs to auditors | Over-shares sensitive data | Provide minimal, redacted, access-controlled extracts. |
| Skipping cross-source reconciliation | Evidence may conflict with deployed state | Cross-check inventories, configs, deployments, and event records. |

## 18. Checklist for Preparing Regulatory Evidence

- [ ] Identify applicable frameworks, versions, scope, and assessment period.
- [ ] List in-scope issuers, OAuth clients, resource servers, token types, and environments.
- [ ] Map each control objective to owner, activity, evidence source, and frequency.
- [ ] Collect design, implementation, and operating evidence; retain change history.
- [ ] Prove checks for signature, issuer, audience, expiry, scope, and business permissions.
- [ ] Prove refresh token lifecycles, rotation, revocation, and reuse detection per policy.
- [ ] Prove secrets, signing keys, and certificates are protected and rotated.
- [ ] Collect traceable logs containing no raw tokens, secrets, or private keys.
- [ ] Document queries, populations, sampling methods, time ranges, and completeness.
- [ ] Redact/pseudonymize personal data and restrict access.
- [ ] Generate manifests, hashes, and chains of custody, and store in controlled evidence vaults.
- [ ] Maintain an exception register, remediation owners, and closure evidence.
- [ ] Conduct independent review before delivering to auditors or customers.
- [ ] Apply retention, legal holds, and deletion per defined requirements.

## 19. Conclusion and References

Regulatory evidence for token security must prove controls are **properly designed, properly implemented, and operating across the right assessment period**. Reliable evidence requires provenance, scope, timestamps, completeness, integrity, and appropriate access controls. Records should cover the full lifecycle: client registration, client authentication, token issuance, claim/scope/audience validation, storage, refresh, rotation, exchange, revocation, logging, and incident response.

Never store raw credentials to prove credentials are protected. Instead, rely on policies, redacted configs, audit events, reference IDs, test reports, approvals, hashes, and chains of custody. Clause mappings must follow actually applicable frameworks/versions and be confirmed by compliance/legal owners; a strong evidence package supports assessments without creating compliance certification by itself.

References to consult:

- **ISO/IEC 27001:2022 and ISO/IEC 27002:2022:** information security management systems and control guidance for identity, access, authentication, logging, monitoring, and cryptography.
- **AICPA Trust Services Criteria:** control evaluation criteria for security, availability, processing integrity, confidentiality, and privacy in SOC 2.
- **NIST SP 800-53 Rev. 5:** security and privacy control catalog, including access control, identification/authentication, and auditing.
- **PCI DSS v4.0.1:** requirements protecting accounts, authentication, access, and logging within applicable scope.
- **GDPR:** principles of accountability, data minimization, storage limitation, and security of processing when evidence contains personal data.
- **HIPAA Security Rule:** administrative, physical, and technical safeguards when systems fall under ePHI scope.
- **RFC 6749 — OAuth 2.0 Authorization Framework:** roles of clients, authorization servers, access tokens, and refresh tokens.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token revocation endpoint.
- **RFC 7519 — JSON Web Token:** JWT structure and claims.
- **RFC 7662 — OAuth 2.0 Token Introspection:** opaque token status inspection.
- **RFC 8693 — OAuth 2.0 Token Exchange:** token exchange and delegation.
- **OWASP Logging Cheat Sheet and Secrets Management Cheat Sheet:** secure log design, sensitive data minimization, and secret lifecycle management.
