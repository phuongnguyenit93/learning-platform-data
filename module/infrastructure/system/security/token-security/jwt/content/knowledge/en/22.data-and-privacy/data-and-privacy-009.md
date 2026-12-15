# Access Controls for Tokens and Decrypted Data Within Internal Systems

## 1. Why Is Internal Access Also a Security Boundary?

In the **SECURITY_TOKEN_SECURITY_JWT — Security - JSON Web Token (JWT)** module, JWTs routinely traverse multiple components: issuers, API gateways, business services, verification systems, message queues, log stores, monitoring tools, and operations teams. Each component may observe the token, parts of the token, or decrypted data.

A system can verify JWT signatures flawlessly yet still leak data if too many components or staff members can read tokens and claims. Internal risks can arise from:

- Services receiving tokens without needing to read all claims.
- Support personnel pasting tokens or payloads into tickets for troubleshooting.
- Logs, traces, dashboards, or analytics tools storing Authorization headers.
- Decrypted data being copied into caches, queues, temporary files, or test environments.
- Shared service accounts authorized to read tokens across multiple tenants.
- Overly broad administrative privileges or missing audit trails.
- Backups and exports persisting longer than their original purpose.

**Both tokens and decrypted data must be protected as sensitive data.** Digital signatures protect integrity and origin relative to trusted keys; they do not restrict who inside the organization is permitted to read tokens or claims.

## 2. Distinguishing Tokens, Claims, and Decrypted Data

Not every form of JWT-related data carries the same sensitivity level. Classify data before assigning access rights.

| Data Type | Examples | Exposure Risk |
| --- | --- | --- |
| Raw bearer token | Compact JWT string in Authorization header | Usable as a credential until expiration or revocation |
| Protected Header | `alg`, `kid`, `typ`, `jku` | May disclose configuration, key IDs, or key sources |
| Decoded Claims Set | `sub`, `email`, `roles`, `scope`, `tenant_id` | May disclose identity, privileges, relationships, or business data |
| Plaintext after JWE decryption | Claims and private data inside JWE | May hold sensitive data encrypted during transport |
| Operational metadata | Issuer, audience, expiration, validation outcome | May reveal system topology or user activity |
| Cryptographic keys | Private signing keys, decryption keys | Could allow mass token forgery or bulk data decryption |

A raw JWT can act as a bearer credential: anyone holding the token can use it if valid and permitted by other checks. Never treat a token as harmless simply because it is an encoded text string.

Standard JWS does not encrypt payloads. Base64url is solely an encoding; anyone holding the token can read its claims absent another encryption layer. With JWE, ciphertext protects confidentiality in transit and at rest, yet once the recipient decrypts it, the resulting plaintext requires strict access controls.

## 3. Building Classification and Data Flow Maps

Before granting access, determine where data travels, who can read it, and why each component needs access.

A data flow map should document:

- Token issuance source and token type.
- First component receiving the token.
- Components performing signature verification, decryption, or introspection.
- Which claims each service reads.
- What data is forwarded to downstream services.
- Where data is cached temporarily or persisted long-term.
- Which fields observability, support, and investigative tools can view.
- Locations of backups, exports, analytics environments, and test environments.
- Retention windows and deletion workflows at each location.

Example data flow:

```mermaid
flowchart LR
    A["Client sends JWT"] --> B["API Gateway"]
    B --> C["JWT Validator"]
    C --> D["Verified claims"]
    D --> E["Service A: receives only subject and scope"]
    D --> F["Service B: receives only tenant and business privileges"]
    C --> G["Redacted audit event"]
    E --> H["Business datastore"]
    F --> H
    G --> I["Security monitoring"]
    H --> J["Backup per retention policy"]
```

Diagrams should reflect the system's actual data flow. Never forward raw tokens to every component solely for convenient re-verification or debugging when passing minimal verified context suffices.

### 3.1. Classification by Purpose and Impact

Internal classification tiers may include:

| Tier | Examples | Access Rules |
| --- | --- | --- |
| Public | Algorithm info or public documentation | Broadly shareable |
| Internal | Issuer identifier, non-sensitive service status | Internal staff/workloads by job duty |
| Sensitive | Subject, tenant, scope, email, business claims | Narrow permissions per purpose and tenant |
| Authentication Secrets | Raw access tokens, refresh tokens, session cookies | Restricted visibility; only components genuinely needing use |
| Cryptographic Secrets | Private keys, decryption keys, signing secrets | Privileged access, managed via KMS/HSM or equivalent |

Exact classifications depend on organizational policy and data category. The same claim can vary in sensitivity by context; for instance, an opaque `sub` can still link to a user profile when joined with other datasets.

## 4. Applying Least Privilege to Workloads

Each service should receive only the data and permissions needed to perform its task. Centralizing token verification can reduce how many places must handle raw JWTs.

### 4.1. Separating Verification Rights from Claim Usage Rights

An architecture might partition responsibilities:

- **Gateway/validator:** receives raw tokens, verifies signatures, issuer, audience, expiration, and mandatory claims.
- **Business service:** receives an identity context or minimal verified claims solely for its own business logic.
- **Audit service:** receives filtered events without raw tokens.
- **Support/analytics:** receives de-identified metadata or aggregated metrics.

Not every system needs a centralized gateway; if individual services verify JWTs themselves, access privileges must be bounded accordingly. What matters is avoiding replicating tokens across components that do not need them.

### 4.2. Minimal Claims per Service

For example, an order-processing request may need only:

```json
{
  "subjectRef": "opaque-user-reference",
  "tenantRef": "tenant-17",
  "permissions": ["orders:read"],
  "authTime": 1795000000
}
```

An order-reading service does not inherently need email, phone number, address, or a full user profile. Forward only fields genuinely needed for business decisions.

Forwarded identity contexts must originate from trusted sources and cannot be spoofed by clients. If internal headers are used, ensure external clients cannot inject or overwrite them; gateways must strip client-supplied values and regenerate headers after verification.

### 4.3. Enforcing Audience and Scope Constraints

`aud` bounds the intended token recipient; scopes/permissions bound granted actions. Services must verify audience and permissions per profile, never accepting overly broad tokens simply because signatures validate.

Never share a multi-purpose administrative token across workloads. Minting tokens scoped by audience, permission, and purpose limits blast radius if a service or account is compromised.

## 5. Human Access Controls

Operations, support, development, and security staff have different needs. Never grant read access to raw tokens or plaintext claims merely because someone belongs to an internal team.

| Role | Appropriate Default Permissions |
| --- | --- |
| Developer | Synthetic data in dev environments; no production tokens needed |
| Support | Session status and redacted error codes; access personal data only when support workflow requires |
| SRE/Operations | Metrics, health, and operational metadata; no need to read full claims |
| Security analyst | Audit events and investigative data scoped to active incidents |
| Privacy/Data governance | Data flow metadata, purposes, retention, and access reports |
| Key custodian | Key operations under privileged workflows; not implicitly authorized to read all payloads |
| Incident commander | Incident coordination privileges; sensitive data reads granted separately per situation |

### 5.1. Role-Based and Attribute-Based Access Control

RBAC defines which roles may perform which classes of actions. ABAC adds attribute conditions such as:

- Tenant or data region assigned to the operator.
- Production vs. non-production environment.
- Access purpose: support, investigation, remediation, or audit.
- Data sensitivity tier.
- Time window and approval state.
- Associated ticket or incident.

For example, a support engineer can view verified token status for an assigned tenant, yet cannot download raw JWTs or private claims belonging to other tenants.

### 5.2. Just-in-Time and Break-Glass Access

For exceptional needs unresolvable via standing permissions:

1. The requester states the specific purpose and scope.
2. The system verifies strong identity and approval authority.
3. Temporary access is granted strictly for the right tenant, object, and data fields.
4. Full audit logs capture actions before and during access.
5. Once expired, privileges revoke automatically.
6. Break-glass activity undergoes post-incident review.

Break-glass is never a shared account or an audit bypass. Workflows must constrain scope and include anomaly detection.

## 6. Protecting Tokens and Claims in Logs

Logs are typically centralized and accessible to many users and systems, making them one of the most common token leakage vectors.

Do not log the following without specific approved justification:

- Full Authorization headers.
- Raw JWTs, refresh tokens, or session cookies.
- Full Claims Sets.
- Decrypted JWE plaintext.
- Private keys, secrets, or signing material.
- Request/response bodies containing tokens or personal data.

Instead, record minimal metadata:

```json
{
  "event": "jwt_validation",
  "issuer_id": "issuer-main",
  "audience": "orders-api",
  "token_type": "access",
  "result": "rejected",
  "reason_code": "EXPIRED",
  "correlation_id": "req-opaque-123",
  "timestamp": "2026-11-16T10:15:30Z"
}
```

This avoids storing tokens, subjects, emails, and unnecessary claims. When investigations require linking events to an account, use controlled internal identifiers or pseudonymous references with explicit access rules and retention.

### 6.1. Redaction Must Happen Before Logging

Dashboard-level redaction hides data only at display time; raw tokens may still sit in log backends, indexes, replicas, and backups. Filter at the source:

- Strip Authorization/Cookie headers before serializing requests.
- Redact sensitive fields in structured logging.
- Never dump token-bearing objects during exception handling.
- Disable full request/response logging by default.
- Audit tracing/APM auto-instrumentation.
- Test error logs, retry paths, and dead-letter queues.

### 6.2. Correlation IDs Are Not Tokens

Use random correlation IDs to link logs across services. Never use raw JWTs, refresh tokens, session IDs, or `jti` as public correlation IDs. If referencing a token during investigation is required, use a purpose-built digest or keyed pseudonym with restricted lookup permissions.

## 7. Tracing, Metrics, and Observability Tools

Distributed tracing can automatically collect HTTP headers, queries, request bodies, or exception contexts. Explicitly configure excluded fields.

Recommended practices:

- Block Authorization and Cookie from trace attributes.
- Never place sensitive claims in span names or metric labels.
- Use standardized error codes instead of full payloads.
- Avoid high-cardinality labels like `jti`, token hashes, or subjects.
- Scope trace access permissions by environment and team.
- Set distinct retention windows for sensitive traces and logs.
- Audit exports sent to external observability vendors.

Metrics should focus on counts and trends: expired token rates, bad signatures, invalid issuers, verification errors, and request counts by audience. Full tokens or claims are unnecessary for generating these metrics.

## 8. Protecting Data in Caches, Queues, and Data Stores

Tokens and decrypted data are frequently copied outside the main request flow.

### 8.1. Caches

- Avoid caching raw tokens unnecessarily.
- When caching verification outcomes, key by issuer/token identity and cap TTL below acceptance expiration.
- Cache minimal claims; never retain sensitive plaintext longer than needed.
- Partition cache access by workload/tenant.
- Protect transport, authenticate clients, and encrypt stored data where required.
- Invalidate caches upon session/token revocation or permission updates per policy.

### 8.2. Message Queues and Event Buses

Never send raw JWTs across queues merely so consumers can read a couple of claims. Prefer events carrying verified subject references, tenants, privileges, or minimal business data.

If tokens genuinely must traverse queues:

- Permit only authorized producers/consumers to publish/read.
- Use TLS and workload authentication.
- Bound retention, replay, and dead-letter queue access.
- Hide payloads in queue management UIs.
- Never put tokens in message keys or topic names.
- Enforce message purge/expiration workflows per retention rules.

### 8.3. Databases, Temporary Files, and Backups

- Minimize storing raw JWTs in databases; store session state or essential metadata instead.
- Encrypt sensitive data at rest when required by threat models.
- Restrict query and export privileges.
- Control temporary files, crash dumps, and memory dumps.
- Protect backups, snapshots, and exports at the same classification tier as source data.
- Define how data in backups expires across backup cycles and retention policies.

Deleting a record in the primary database does not automatically purge copies in replicas, caches, queues, backups, logs, or analytics platforms.

## 9. Post-Decryption JWE Data

JWE provides plaintext confidentiality when properly encrypted with securely managed keys. However, once a recipient decrypts it, plaintext faces the same internal exposure paths as ordinary application data.

Principles:

- Only workloads with a business need may decrypt.
- Private decryption keys must not be distributed to every service for convenience.
- Prefer decrypting at trust boundaries close to where data is consumed.
- Never log plaintext or inject it into traces.
- Forward only required claims to downstream services.
- Clear temporary plaintext once processing completes as runtime allows.
- Restrict access to crash dumps, heap dumps, and debug endpoints.

If multiple services all need to decrypt the same token, re-evaluate service boundaries. One trusted service can decrypt and forward minimal identity context rather than broadly distributing private keys.

### 9.1. Do Not Confuse Encryption with Access Control

Encryption protects data when parties lacking the key access ciphertext. It does not restrict what legitimate key holders do with plaintext after decryption.

For instance, if ten services share access to one decryption key, all ten can decrypt the payload. If only two services need to read sensitive claims, restrict decryption privileges or design purpose-specific payloads/keys to narrow access.

## 10. Key Management and Privileged Access

Private signing keys and decryption keys carry higher sensitivity than raw tokens. Anyone authorized to use a private signing key can mint forged JWTs; anyone authorized to use a decryption key can read corresponding JWE payloads.

Recommended practices:

- Store keys in KMS, HSM, or equivalent secret management systems where appropriate.
- Separate key administration rights from key usage rights.
- Grant signing/decryption permissions to specific workload identities.
- Use key policies to constrain algorithms, key purpose, and operations.
- Never export private keys without approved justification.
- Audit all sign, decrypt, export, rotate, and disable operations.
- Rotate keys systematically while maintaining necessary overlap windows.
- Maintain emergency revocation and key-compromise response workflows.

Never grant KMS admin rights merely because a service needs to sign or decrypt. Cryptographic usage rights and policy/lifecycle management rights should be separated.

## 11. Workload Authentication and Internal Channel Protection

Never treat internal networks as unconditionally trusted zones. Every service needs its own identity and mutual authentication when communicating with peers.

Use:

- Dedicated workload identities or service accounts per application.
- Mutual TLS (mTLS) to authenticate both endpoints.
- OAuth client credentials or service-to-service tokens with distinct audiences/scopes.
- Network segmentation and policies restricting call paths.
- Credential rotation and workload identity revocation.

Avoid sharing one secret or service account across multiple services whenever separation is feasible. When a workload is compromised, distinct identities contain blast radius and pinpoint access sources in audit trails.

## 12. Tenant and Environment Isolation

In multi-tenant systems, all token/claim access must be bound to a verified tenant context.

- Never trust tenant values solely from client-supplied headers.
- Verify tenant claims per issuer/profile and verify subject permissions within that tenant.
- Namespace caches, database keys, log access, and object storage by tenant where needed.
- Prevent tenant A support staff from querying tenant B claims.
- Never use production tokens in dev, test, or demo environments.
- Use synthetic data and mock tokens in non-production environments.
- Isolate credentials, signing keys, encryption keys, and service identities by environment.

A tenant ID inside a JWT does not replace authorization. A token carrying a valid `tenant_id` claim must still be checked to ensure both the user and workload are permitted to operate on that tenant.

## 13. Data Minimization and Privacy by Design

JWTs should not become comprehensive user profiles. Claims should carry only data needed for verification or authorization decisions.

Before placing a claim in a token, ask:

1. Does the receiving component genuinely need this claim?
2. Can an opaque identifier substitute for email, name, or personal info?
3. Can data be queried via an access-controlled API instead of copied into the token?
4. Could the claim change while the token remains valid?
5. If the token is logged or leaked, what impact does this claim create?
6. Which audiences might receive this token?

Never place passwords, other refresh tokens, private keys, full financial records, or unneeded secrets into claims. JWE can protect payload confidentiality, yet does not eliminate the need for data minimization.

### 13.1. Pseudonymization and Linkable Data

Opaque subject IDs or pseudonymous identifiers reduce direct identity exposure. However, a stable identifier can still correlate a user's activities across requests or datasets.

Therefore:

- Scope identifiers by audience or purpose when cross-linking must be reduced.
- Restrict permissions to map opaque IDs back to real identities.
- Never treat unkeyed hashes of emails or phone numbers as anonymous.
- Protect mapping tables as sensitive data.

## 14. Retention, Deletion, and Privacy

Every copy of a token or claims must have a defined purpose and retention window. Retention should not exceed what is necessary for verification, auditing, investigation, or defined compliance obligations.

| Storage Location | Retention Questions to Answer |
| --- | --- |
| Request memory | When does processing finish and drop references? |
| Cache | What is the max TTL? Is it invalidated upon revocation? |
| Queue | How long do messages persist? Do dead-letter queues have separate retention? |
| Logs/traces | Which fields are kept, who reads them, when are they purged? |
| Database | Is storing tokens/claims genuinely necessary, or is status sufficient? |
| Backups/snapshots | What is the backup cycle and when do copies expire? |
| Support tickets | Are tokens or plaintext attached? When are they purged? |

When handling data deletion requests, evaluate all replicas and dependent systems. Some backup copies may expire only at cycle end; this must be documented clearly in retention policies with access controls enforced in the interim.

## 15. Auditing Sensitive Data Access

Audit logs should answer:

- Who or which workload accessed the data?
- Which data, belonging to which issuer/tenant, was accessed?
- What action occurred: reading tokens, decrypting, exporting, signing, or altering policy?
- What was the purpose and associated ticket/incident?
- Was access granted via standing roles or JIT/break-glass?
- When, from what source, and with what outcome did access occur?

Audit logs must be tamper-resistant and readable only by authorized staff. Never write raw tokens or plaintext into audit logs to prove access occurred; log object references, data classifications, actions, and outcomes.

### 15.1. Detecting Anomalous Behavior

Examples of alert-worthy signals:

- A workload suddenly reading tokens/claims across many tenants.
- Support staff accessing data outside assigned tickets or approved hours.
- A service identity invoking decryption operations at an unusual spike rate.
- Repeated bulk exports or downloads of sensitive data.
- Accessing expired or revoked tokens without business justification.
- A privileged account modifying policies or disabling auditing.

## 16. Emergency Access Workflow

During an incident, security teams may need to inspect partial token data or plaintext to scope impact. Emergency workflows should:

1. Record the incident ID and investigative purpose.
2. Specify the exact token/issuer/tenant and fields to inspect.
3. Require two-person approval or risk-appropriate sign-off.
4. Grant time-bound, narrowly scoped JIT access.
5. Use audited access tools; never copy tokens into chat or regular tickets.
6. Redact unnecessary data in reports.
7. Revoke privileges immediately upon completion.
8. Review audit logs and purge temporary copies per retention policy.

If a token is exposed during investigation, treat it as a compromised credential: assess usability, revoke tokens/sessions if possible, and trace where copies spread.

## 17. Pseudocode for Claims Access Control

A service can receive a verified identity context rather than a raw JWT:

```text
function handleBusinessRequest(request, verifiedContext):
    require verifiedContext.signatureVerified
    require verifiedContext.issuer in trustedIssuers
    require verifiedContext.audience includes thisService
    require verifiedContext.tokenType == "access"

    tenant = verifiedContext.tenant
    subject = verifiedContext.subject

    require workloadMayAccessTenant(thisWorkload, tenant)
    require subjectMayPerform(subject, request.action, tenant)

    claimsNeeded = selectOnlyRequiredClaims(
        verifiedContext,
        ["sub", "tenant_id", "scope"]
    )

    audit({
        actor: thisWorkload,
        tenant: tenant,
        subjectRef: pseudonymize(subject),
        action: request.action,
        result: "authorized"
    })

    return executeBusinessOperation(request, claimsNeeded)
```

This is policy-illustrating pseudocode. In real implementations, identity contexts must travel over authenticated internal channels and cannot be forged by external clients. Services must still enforce resource-specific authorization; verified claims do not automatically grant universal access.

## 18. Test Scenarios

| Scenario | Expected Outcome |
| --- | --- |
| Developer accesses raw production token | Denied without special authorization |
| Support views redacted token status | Sees only fields permitted for assigned tenant/ticket |
| Logging request with Authorization header | Header stripped or redacted prior to write |
| APM auto-captures HTTP headers | Authorization/Cookie absent from traces |
| Service A needs only subject and scope | Does not receive unnecessary email/profile claims |
| Client spoofs tenant header | Gateway strips it and builds context from verified claims |
| Tenant A workload accesses Tenant B data | Denied and audited |
| JWE token decrypted | Plaintext exists only inside authorized workload |
| Staff uses break-glass access | Requires approval, time limit, auditing, and revocation |
| Cache holding sensitive claims hits TTL | Entry purged or no longer usable |
| Backup contains token data | Protected under matching classification and retention policy |
| Revoked token appears in retry queue | Consumer verifies status per policy before executing |
| Workload identity revoked | Subsequent internal requests denied |
| Service exports large volume of claims | Rate-limited, alerted, and audited |
| Data deletion request | Covers logs, caches, queues, backups, tickets, and exports |

## 19. Design Checklist

- [ ] Mapped every path raw JWTs, claims, and JWE plaintext traverse.
- [ ] Classified data by sensitivity and processing purpose.
- [ ] Only required components receive raw tokens or decryption rights.
- [ ] Downstream services receive minimal identity context/claims where appropriate.
- [ ] Audience, scope, tenant, and workload identities are validated independently.
- [ ] Human permissions follow least privilege, RBAC/ABAC, and tenant boundaries.
- [ ] Privileged access uses JIT/break-glass with approval, auditing, and auto-expiry.
- [ ] Authorization/Cookie headers, raw JWTs, and plaintext are redacted at log sources.
- [ ] APM, tracing, metrics, error reporting, and dashboards do not leak tokens.
- [ ] Caches, queues, databases, temp files, and backups have clear access controls and retention.
- [ ] JWE plaintext is decrypted only within authorized workloads.
- [ ] Private signing/decryption keys are protected via KMS/HSM or equivalent controls.
- [ ] Separate workload identities, authenticated internal channels, and network segmentation exist.
- [ ] No production data or real tokens used in dev/test environments.
- [ ] Claims are minimized; opaque IDs are not mistaken for anonymous data.
- [ ] Access audits contain no raw tokens and detect anomalous exports.
- [ ] Deletion workflows account for replicas, caches, queues, logs, tickets, and backups.
- [ ] Unauthorized access across workloads, roles, and tenants has been tested.

## 20. Self-Check Questions

**Question 1.** Why should raw JWTs be treated as sensitive data?

**Answer:** Because bearer tokens can act as credentials; additionally, claims may carry personal info, privileges, and business data.

**Question 2.** Does JWS Base64url encoding keep claims secret?

**Answer:** No. Base64url is only an encoding; standard JWS payloads can be read without any key.

**Question 3.** Does JWE remove the need for plaintext access controls?

**Answer:** No. Once decrypted, plaintext must be governed by access controls, data minimization, logging rules, and retention policies.

**Question 4.** Why should downstream services receive minimal claims?

**Answer:** To minimize the number of components able to read sensitive data and contain blast radius if a workload is compromised.

**Question 5.** Should Authorization headers be logged for debugging?

**Answer:** No. Redact at the source and use correlation IDs with standardized error codes.

**Question 6.** Is RBAC alone enough for tenant isolation?

**Answer:** Not always. Combine it with tenant attributes, workload identities, and resource-level authorization checks.

**Question 7.** Does break-glass mean bypassing audit logs?

**Answer:** No. Emergency access requires defined purpose, narrow scope, proper approval, time bounds, and auditing.

**Question 8.** Does deleting a token from the primary database mean every copy is gone?

**Answer:** No. You must account for caches, replicas, queues, logs, backups, temp files, traces, and tickets.

## 21. References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT structure and claims.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): protecting and decrypting JWE plaintext.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): secure practices for issuing and verifying JWTs.
- [NIST SP 800-53 Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): access control, auditing, least privilege, and system data protection.
- [NIST SP 800-207 — Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final): authenticating and authorizing by identity, resource, and context.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): data to strip/mask from logs and log protection.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): permissions, lifecycle, and auditing for secrets.
- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html): protecting sensitive data at rest.

**Takeaway:** Proper JWT verification alone does not protect data from internal users or overly privileged workloads. Classify raw tokens, claims, and plaintext; grant access by workload, user, tenant, and purpose; minimize forwarded data; redact logs/traces at the source; protect keys, caches, queues, and backups; audit privileged access; and enforce explicit retention windows.
