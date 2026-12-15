# Credential access audit: auditing credential access

> **Chapter:** Credential storage  
> **Scope:** The **SECURITY_AUTHENTICATION_FUNDAMENTALS** module explores identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity linking, and account recovery. This lesson focuses on auditing credential access and usage: who or which workload read, created, modified, used, or revoked a secret; how to record evidence without putting the secret itself into logs; and how to detect and investigate anomalous access behavior.

## 1. Learning objectives

After this lesson, learners can:

1. Explain the purpose and scope of credential access auditing.
2. Distinguish audit events from application logs, authentication logs, and business transaction logs.
3. Identify events requiring recording when accessing secret managers, vaults, KMS, HSMs, and credential registries.
4. Design event schemas containing actor, subject, workload, resource, action, outcome, and correlation ID.
5. Record secret access without logging passwords, API keys, tokens, private keys, or OTPs.
6. Apply least privilege, separation of duties, dual control, and break-glass auditing.
7. Protect the integrity, queryability, and retention of the audit trail.
8. Detect anomalous access, secret enumeration, bulk exports, and privilege misuse.
9. Implement audit events in Java/Spring and build a test matrix.

## 2. What is credential access auditing?

**Credential access audit** is the structured recording of actions involving credentials and credential stores so you can answer:

- Who or which workload requested access?
- Which credential/resource did they access?
- Was the action read, create, update, rotate, disable, or revoke?
- Was the request allowed or denied?
- When did the action occur, from which workload/client, and under which request/change?
- Which policy or approval granted access?
- Was the credential subsequently used, exported, or replaced?

Auditing does not mean recording secret values. The goal is to capture **evidence of actions and context** sufficient for detection and investigation without turning logs into a secondary credential store.

For example, a secret manager records that workload `payment-api` read version 7 of the payment provider secret, permitted by policy `workload-payment-prod`, with outcome allowed, without logging the plaintext secret.

## 3. Why does credential access need dedicated auditing?

Credentials are assets capable of directly unlocking access. If a password, API key, client secret, private key, or refresh token is exposed, attackers can act under the legitimate subject's identity.

Risks to observe:

- Developers reading production secrets outside their duties.
- Workloads reading bulk secrets outside their scope.
- Credentials exported or copied to other environments.
- Admins invoking break-glass access without a ticket or approval.
- Stale secrets still being read after rotation.
- Service accounts accessing secrets at unusual hours.
- Offboarded users retaining ongoing credential access.
- Attackers enumerating secret names or probing key IDs.
- Attackers altering policies or creating new secrets to maintain persistence.

Authentication logs tell you a principal logged in. Credential access audits tell you what that principal did with authentication assets afterward. Both log types complement each other.

## 4. Distinguishing log types

| Log type | What it records | Example |
|---|---|---|
| Authentication log | Outcome of identity verification | User logged in with a passkey |
| Authorization decision log | Allow/deny policy decisions | Workload permitted to read secret X |
| Credential access audit | Actions on credentials or secret stores | Secret version 7 was read |
| Application log | Technical processing state | Client initialized connection to payment provider |
| Business audit | Business actions | User approved a payment |
| Infrastructure audit | Control-plane/infrastructure changes | Vault policy or KMS key modified |

An event can link across log types via correlation ID, trace ID, or operation ID. Never copy raw tokens/cookies/private keys across systems merely for correlation.

## 5. Assets and surfaces to audit

Credential access audits must cover both secret storage and its management paths:

| Asset/surface | Actions to observe |
|---|---|
| Password verifier store | Create/update verifier, reset, disable account |
| Secret manager/vault | Read, write, list, export, version, delete |
| KMS/HSM | Sign, decrypt, unwrap, key creation, disable, rotation |
| Certificate authority | Issue, renew, revoke, export certificate metadata |
| API key registry | Create, reveal-once, verify, rotate, revoke |
| TOTP store | Create pending seed, activate, replace, revoke |
| Passkey registry | Register, rename metadata, disable, remove credential |
| OAuth token store | Issue, exchange, refresh, revoke, introspect |
| Recovery service | Create grant, consume, cancel, expire |
| Backup/archive | Snapshot, restore, export, and backup access |
| Policy/control plane | Grant roles, edit ACLs, modify policies, alter trust configs |

Not every system can audit every private-key use inside secure hardware. Record whichever operations the provider exposes, such as key handle, operation type, caller identity, outcome, and policy decision.

## 6. Actor, subject, and resource in audit events

Events must distinguish the caller, the represented identity, and the affected credential:

- **Actor:** user, service, or admin directly submitting the request.
- **Subject:** account/client/workload on whose behalf the action runs.
- **Workload identity:** service/process authenticated at the connection layer.
- **Resource:** secret, key, certificate, token family, or credential record.
- **Action:** read, list, create, update, rotate, revoke, sign, decrypt, or export.
- **Outcome:** allowed, denied, failed, pending, or partial.
- **Context:** environment, tenant, client, request ID, policy version, and approval.

Example:

~~~text
event_type = credential.secret.read
actor = workload:payment-api
subject = service-account:payment-prod
resource_id = secret://prod/payment/provider-key
resource_version = 7
action = READ
outcome = ALLOWED
environment = production
policy_id = workload-payment-prod
request_id = req-7a12
timestamp = server-generated-time
~~~

Never use a secret value as the `resource_id`. Resource identifiers should be logical names or internal IDs free of secrets.

### Delegated access

If an admin acts on behalf of a user or a service calls a vault for another workload, audits must record `actor` and `subject` separately. Recording only `subject` prevents investigators from seeing who actually performed the action.

## 7. Which events should be recorded?

### 7.1. Reads and usage

- Secret read/get.
- Secret version read.
- Key sign/decrypt/unwrap operations.
- Certificate/private-key operations where emitted by the provider.
- Token refreshes or exchanges.
- Recovery code verifications.
- Failed or denied credential verifications.

### 7.2. Lifecycle

- Credential requested, created, and activated.
- Secret version created/updated.
- Rotation started/completed/failed.
- Credential suspended, revoked, expired, or replaced.
- Recovery grant issued/consumed/cancelled.
- Certificate issued/renewed/revoked.
- API key revealed once or activation completed.

### 7.3. Governance and administration

- Policy/ACL changes.
- Role/group membership changes.
- Secret permissions granted/removed.
- KMS key policy changes.
- Break-glass started/ended.
- Dual approvals requested/approved/denied.
- Audit sink, retention, or export configuration changes.

### 7.4. Failures and anomalies

- Access denied.
- Unknown secret ID.
- Invalid key handle.
- Expired/revoked credential used.
- Rate limit exceeded.
- Bulk list/export attempts.
- Missing or expired approvals.
- Audit delivery failures.

Never record only successful reads. Denied requests are vital signals of enumeration, privilege probing, or credential misuse.

## 8. Which metadata belongs in events?

A practical schema can include:

| Field | Purpose |
|---|---|
| `event_id` | Unique event ID |
| `event_type` | Action category |
| `occurred_at` | Timestamp generated by a trusted system |
| `actor_id` | Actor identity |
| `subject_id` | Represented identity |
| `workload_id` | Authenticated workload/client |
| `tenant_id` | Verified tenant context |
| `resource_id` | Logical ID of the credential/secret |
| `resource_version` | Secret/key/certificate version |
| `action` | Read/write/rotate/revoke/sign/decrypt |
| `outcome` | Allowed/denied/failed/partial |
| `reason_code` | Policy-defined reason |
| `policy_id/version` | Governing policy |
| `source_service` | Emitting service |
| `request_id/trace_id` | Request correlation |
| `approval_id` | Approval reference if applicable |
| `environment` | Dev/staging/production |

Timestamps must be generated server-side or by a managed time source. Clients must never self-assert timestamps as sole evidence. Synchronize system clocks and monitor drift.

## 9. Never put secrets into audit logs

Data that must never enter audit events:

- Plaintext passwords or password reset secrets.
- API keys, client secrets, or database passwords.
- Access tokens, refresh tokens, ID tokens, or authorization codes.
- Session cookies, bearer tokens, or `Authorization` headers.
- Private keys, seed phrases, or recovery codes.
- TOTP seeds, provisioning URIs, or QR codes containing seeds.
- Request/response bodies that may hold credentials.
- Decrypted secrets or values returned by a vault.

Substitute safe metadata:

- Secret ID/key ID.
- Version.
- Credential type.
- Operation type.
- Caller identity.
- Result and reason code.
- Approval/change ticket reference.

Never arbitrarily hash secrets and log the hashes. Hashes can become sensitive data enabling correlation or guessing attacks on low-entropy secrets. Use opaque resource IDs or system-managed keyed identifiers when correlation is needed.

## 10. Auditing reads vs. auditing usage

Some systems distinguish two events:

- **Read/access:** a workload fetches a secret from the secret manager.
- **Use:** the workload uses the credential to authenticate to a database, API, or provider.

A secret manager sees reads, yet does not know how the app subsequently used the secret. The resource server/provider can log usage or authentication outcomes. Both events link safely via workload identity, key ID, or operation ID.

Example:

1. `payment-api` reads secret version 7.
2. `payment-api` opens a connection to the provider.
3. The provider authenticates the client successfully.
4. Audits record the access event at the vault and the authentication event at the provider.

If vault reads succeed while provider logins fail repeatedly, that may signal an invalid secret, unsynchronized rotation, or abuse.

Never claim a secret was used solely because a read event occurred. Record the exact evidence observed by each system.

## 11. Authorization before secret access

Auditing provides visibility, not authorization. Before returning a secret or running a crypto operation, the store/provider must verify:

- The actor/workload is authenticated.
- Subject and tenant come from trusted sources.
- The resource lies within the caller's authorized namespace/owner scope.
- The specific action is permitted by policy.
- Environment and audience match.
- The secret version is active and unrevoked.
- Any required approval/dual control remains valid.
- The context does not violate time windows or incident restrictions.

Use deny-by-default. Without an explicit allow policy, deny access. Denials still produce audit events with appropriate reason codes.

### Least privilege

- Workloads read only exact required secrets.
- Developers lack default permission to read production secrets.
- CI/CD accesses secrets only within approved pipelines/environments.
- Operators may view metadata without necessarily revealing secrets.
- KMS key usage is separated from key administration.
- Backup operators do not automatically hold decryption rights across all backups.

## 12. Separation of duties and dual control

No single person should be able to create credentials, self-approve, read production secrets, and erase audit trails.

Separation of duties can divide roles among:

- Requester asking for access.
- Owner/resource custodian confirming intent.
- Security approver authorizing sensitive access.
- Secret manager enforcing policy.
- Auditor reading audit evidence only.
- Platform operator managing infrastructure without default plaintext secret reads.

High-risk operations such as key export, backup decryption, or KMS policy edits can require dual control: two independent principals approving. Audits must record each approver, timestamp, decision, and approved operation.

Never grant open-ended universal approvals. Approvals must bind resource, action, subject, justification, and expiration.

## 13. Break-glass access

Break-glass grants emergency access when standard workflows cannot handle severe incidents. Because it bypasses routine constraints, it requires tight control and auditing.

Requirements:

1. Justification and incident/ticket reference.
2. Strong principal verification.
3. Minimal resource/action scope.
4. Short lifetime with automatic expiration.
5. Dual approval where operational conditions allow.
6. Notification to security owners.
7. Logging all reads/uses/exports and policy changes.
8. Mandatory post-incident review.
9. Credential rotation if secrets were revealed or exposure suspected.

Break-glass must never become a daily-use account or an audit-bypass mechanism. If the audit sink is down, policy must specify under which conditions emergency operations are permitted, where temporary evidence is buffered, and how it reconciles afterward.

## 14. Protecting audit trail integrity

Audit logs only hold value if audited parties cannot silently alter or erase evidence.

Protection layers:

- Ship events to a logging system isolated from the secret manager.
- Separate append/write permissions from read/export permissions.
- Use immutable/WORM storage or retention locks for critical events.
- Use hash chaining or batch signatures to detect tampering where appropriate.
- Synchronize clocks and record source identities.
- Replicate to an independent region/system.
- Monitor event gaps, ingestion delays, and sink failures.
- Audit changes to log configuration, retention, and exports.
- Prevent single admins from wiping both primary sources and replicas.

Hash chains do not protect logs if attackers can modify both the data and the verification anchor/key. Protect signing keys, checkpoints, and independent replicas.

~~~mermaid
flowchart LR
    V["Vault / KMS / credential store"] --> E["Structured audit event"]
    E --> C["Collector / validation"]
    C --> S["Central append-only log"]
    C --> W["Immutable archive"]
    S --> D["Detection and SIEM"]
    W --> I["Forensic investigation"]
    D --> A["Alert / incident workflow"]
    S --> M["Audit integrity monitor"]
~~~

## 15. Alerting and detection use cases

Valuable detection rules include:

| Use case | Signal | Suggested response |
|---|---|---|
| Secret enumeration | Numerous unknown secret IDs or denied reads | Rate-limit, alert, inspect caller |
| Bulk secret access | Workload reading many uncommon secrets | Restrict, verify deployment/change |
| Human access to production | User reading production secrets outside change windows | Alert, review approvals |
| Offboarded identity access | Disabled principal continues attempting access | Deny and open incident |
| New workload reads old secret | New service identity reads legacy secret | Check rollout and ownership |
| Break-glass misuse | Emergency access lacking incident reference | High-severity alert, review |
| Policy tampering | Unusual ACL/KMS policy modifications | Dual control and incident |
| Secret read then suspicious login | Vault read followed by provider authentication anomaly | Correlate and rotate if needed |
| Repeated denied decrypts | Multiple failed crypto operations | Investigate key misuse |
| Audit silence | Zero events while workloads remain active | Inspect pipeline/collectors |

Alerts should never rely solely on a single new IP. Correlate principal, workload, resource sensitivity, action, timing, deployment context, and access history.

## 16. SIEM and correlation

A SIEM can correlate:

- Vault/KMS access events.
- IdP authentication events.
- Authorization decisions.
- Cloud control-plane audits.
- Kubernetes/orchestrator workload events.
- Database/provider authentications.
- CI/CD deployment/change events.
- Endpoint detection and incident telemetry.

Example chain:

1. A developer logs in from a new device.
2. The developer is granted a role to read production secrets.
3. Secrets are read outside a change window.
4. A new workload uses that credential to call a provider.
5. The provider logs access from an unusual network/region.

Each event alone might appear benign; the sequence and timing expose the risk. Correlate safely using event IDs, principal IDs, workload IDs, resource IDs, and request correlation. Secret values never need to enter the SIEM.

## 17. Retention, privacy, and audit data

Audits can carry sensitive information even without secrets:

- Usernames/employee IDs.
- Workload topology.
- Secret names reflecting internal architecture.
- IPs, device metadata, and work schedules.
- Ticket/incident references.
- Relationships between services and resources.

Principles:

- Collect only metadata needed for security and compliance.
- Set retention by purpose, regulation, and sensitivity.
- Restrict audit access by role.
- Encrypt in transit and at rest.
- Audit reads/exports of audit logs.
- Redact unnecessary PII.
- Maintain legal hold/incident preservation processes.
- Securely delete or archive upon retention expiry.

Do not retain all logs indefinitely by default. Overly long retention increases breach exposure and cost, while too-short retention blinds investigations. Align retention across online search, immutable archives, and forensic evidence.

## 18. When the audit pipeline fails

If a secret manager permits reads while the audit collector drops events, evidence is lost. Define failure semantics:

| Scenario | Recommended behavior |
|---|---|
| Audit sink temporarily slow | Durable buffering, retries, and ingestion-lag alerts |
| Buffer full | Enforce sensitivity-based policy; never silently drop events |
| Audit storage unavailable during production secret read | Fail closed or use approved durable local queues per policy |
| Duplicate events from retries | Deduplicate by event ID while preserving delivery evidence |
| Out-of-order events | Use timestamps/sequences/versions and correlation |
| Collector compromised | Isolate, fail over to independent sink, and preserve evidence |
| Integrity verification fails | Flag evidence degraded and open an incident |

Never assume logs were persisted simply because an application logger raised no error. Monitor end-to-end: event created, collector accepted, durable storage confirmed, and SIEM indexed.

### Fail-open or fail-closed?

For production secret access or private-key operations, lost auditing can justify denying access because actions go unmonitored. Some environments permit encrypted, capacity-bounded durable local buffers to maintain short-term availability. Policy owners must approve the decision and enforce alerting.

Never fail open indefinitely or skip auditing without emitting compensating events afterward.

## 19. Java/Spring: event model for credential audits

Example metadata-only model:

~~~java
enum CredentialAction {
    READ,
    LIST,
    CREATE,
    ROTATE,
    REVOKE,
    SIGN,
    DECRYPT
}

enum AuditOutcome {
    ALLOWED,
    DENIED,
    FAILED,
    PARTIAL
}

record CredentialAuditEvent(
    UUID eventId,
    Instant occurredAt,
    String actorId,
    String subjectId,
    String workloadId,
    String tenantId,
    String resourceId,
    String resourceVersion,
    CredentialAction action,
    AuditOutcome outcome,
    String reasonCode,
    String policyVersion,
    String requestId,
    String approvalId
) {}
~~~

Never add plaintext secret, token, password, or private key fields to events. Schemas must be governed and validated to prevent apps from stuffing sensitive data into free-form fields.

### Emitting events around access decisions

~~~java
@Service
class AuditedSecretReader {
    private final SecretAuthorizationPolicy policy;
    private final SecretStore secretStore;
    private final CredentialAuditPublisher audit;

    AuditedSecretReader(
            SecretAuthorizationPolicy policy,
            SecretStore secretStore,
            CredentialAuditPublisher audit) {
        this.policy = policy;
        this.secretStore = secretStore;
        this.audit = audit;
    }

    SecretValue read(
            WorkloadPrincipal actor,
            String secretId,
            RequestContext context) {

        AccessDecision decision =
            policy.evaluate(actor, secretId, CredentialAction.READ, context);

        if (!decision.allowed()) {
            audit.publish(CredentialAuditEventFactory.denied(
                actor, secretId, decision, context
            ));
            throw new AccessDeniedException("Secret access denied");
        }

        SecretValue value = secretStore.read(secretId);

        audit.publish(CredentialAuditEventFactory.allowed(
            actor, secretId, value.version(), decision, context
        ));
        return value;
    }
}
~~~

This is an illustrative example. Production must ensure events persist durably as required before/after returning secrets and handle cases where a secret read succeeds yet audit publishing fails. Never log `SecretValue` objects or pass them into exceptions.

### Outbox for audit events

If audit events must commit alongside credential mutations in the same database, use a transactional outbox. When the secret store and audit sink are separate systems lacking shared ACID transactions, use durable event queues, retries, idempotent consumers, and delivery tracking to prevent evidence loss.

## 20. Java: redaction and schema validation

Avoid logging full request objects. Build allowlisted audit DTOs holding only permitted fields:

~~~java
record SecretAccessAuditView(
    String actorId,
    String resourceId,
    String action,
    String outcome,
    String requestId
) {}

SecretAccessAuditView toAuditView(
        WorkloadPrincipal actor,
        String resourceId,
        CredentialAction action,
        AuditOutcome outcome,
        String requestId) {
    return new SecretAccessAuditView(
        actor.id(),
        resourceId,
        action.name(),
        outcome.name(),
        requestId
    );
}
~~~

Allowlists outperform denylists because new fields added to requests never flow automatically into audits. Supplement with secret scanning on logs/test fixtures and validate serialized events prior to transmission.

## 21. Common pitfalls

| Mistake | Consequence | Fix |
|---|---|---|
| Logging plaintext secrets for debugging | Logs become a credential store | Log only resource ID/version/action |
| Logging only successful reads | Misses probing and enumeration | Log denied/failed events as well |
| Logging subject without actor | Unknown who acted on user's behalf | Record actor and subject separately |
| Logging raw tokens/cookies for correlation | Exposes bearer credentials | Use safe request/event IDs |
| Admins able to edit and delete logs | Evidence destroyed | Immutable archives, separated roles, integrity monitoring |
| Audits stored solely inside secret store | Compromising store wipes evidence too | Independent sink and immutable copies |
| Not auditing policy changes | Attackers expand privileges undetected | Audit role/ACL/KMS policy updates |
| Not auditing exports/lists | Bulk secret exfiltration goes unnoticed | Audit list/export actions and volume metadata |
| Ignoring audit pipeline lag | Events drop silently | End-to-end delivery monitoring |
| Break-glass without expiry | Emergency access becomes permanent | TTLs, incident references, post-reviews |
| Unchecked free-form fields in schemas | Developers accidentally log secrets | Allowlist schemas and validation |
| Arbitrarily logging hashed secrets | Creates sensitive oracles/correlation | Opaque resource IDs or keyed references |
| Infinite retention | Increases privacy risk and cost | Purpose-driven retention |
| Retries creating uncontrolled duplicates | Skews metrics and investigations | Event IDs and idempotent ingestion |

## 22. Credential access audit test matrix

| Test | Expected outcome |
|---|---|
| Workload reads permitted secret | Audit records actor, resource ID/version, action, and ALLOWED |
| Workload reads out-of-scope secret | DENIED event recorded |
| Non-existent secret ID | Failure event recorded without leaking secret values |
| User lists many secrets | List operation audited and quota/policy enforced |
| Bulk export | Volume audited and alerts triggered per policy |
| Admin modifies ACL | Records actor, before/after metadata, approval, and policy version |
| KMS decrypt/sign | Records key ID, operation, caller, and outcome |
| Secret rotation | Records new version and old version status |
| Secret revocation | Verifier/store denies subsequent access |
| Break-glass lacking ticket/approval | Denied or alerted per emergency policy |
| Break-glass expiration | Privileges automatically expire |
| Dual approval missing second approver | Action blocked |
| Event containing password/API key/token | Schema/secret scanner rejects or flags; never ingested |
| App exception containing secret | Redaction holds; raw exception data excluded |
| Audit sink unavailable | Durable buffer or fail-closed per policy; alerts fire |
| Collector retries event | Ingestion idempotent by event ID |
| Out-of-order events | Correlatable via timestamp/sequence/version |
| Log tampered by admin | Integrity monitor detects it |
| Offboarded user attempts secret read | Access denied and incident signal emitted |
| New workload reads production secret | Alert or approval check triggered per policy |
| Audit log exported | Export action itself audited |
| Secret store backup restored | Audits and credential statuses not improperly rolled back |
| Secret read succeeds while audit publish fails | Partial/fail-closed behavior enforced and observed |
| SIEM misses events | Delivery monitoring alerts |

Test both event contents and end-to-end delivery. Verify zero secrets appear in events, application logs, traces, metric labels, exceptions, or test reports.

## 23. Analysis scenarios

### Scenario A: developer reads production secrets after hours

A developer logs in legitimately and reads numerous production secrets outside services they own.

**Analysis:** Valid authentication does not authorize access. Audits need actor, resource, action, policy, and outcome; detection correlates secret count, environment, owner, and change windows. Revoke permissions and investigate the endpoint.

### Scenario B: secrets exported yet logs record only "read"

An admin downloads dozens of secrets to a personal machine. The system emits only a generic `read` event.

**Analysis:** The event model fails to distinguish reads, lists, exports, and bulk retrievals. Add action/volume metadata, export events, approval IDs, and threshold alerts.

### Scenario C: attacker wipes logs after break-glass access

An attacker compromises an admin role, reads secrets, and deletes logs within the same system.

**Analysis:** The audit sink shared a trust boundary and admin authority. Isolate the sink, enforce immutable archives, separate duties, and audit log-configuration edits.

### Scenario D: secret read succeeds yet audit publish fails

An application retrieves a secret from the vault while the collector is unavailable. The app proceeds normally and no event is saved.

**Analysis:** Approved failure semantics are needed: durable local/outbox queues or fail-closed for sensitive secrets. Alert on ingestion lag and reconcile pending events.

### Scenario E: legacy workload keeps reading old secret post-rotation

A secret was rotated, yet an old instance continues reading the prior version and calling the provider with old credentials.

**Analysis:** Audits need resource version and workload identity. Correlate reads with provider authentications; revoke the old version per overlap policy and patch stale instances.

## 24. Design and operations workflow

Before releasing credential access auditing, verify:

1. Which secret stores, KMS, HSMs, CAs, token stores, and backups are in scope?
2. Do read, list, export, sign, decrypt, rotate, revoke, and policy changes emit distinct events?
3. From which trusted sources are actor, subject, workload, tenant, and resource derived?
4. Is the event schema allowlisted and free of secrets?
5. Are denied/failed accesses and rate-limit events recorded?
6. Are correlation IDs, policy versions, resource versions, and approval references included?
7. Is the audit sink isolated from the secret store and admin authority?
8. Do events have immutability/archival/integrity protections?
9. How are retention and audit read/export permissions governed?
10. Does break-glass enforce TTLs, approvals, notifications, and post-reviews?
11. Does the audit pipeline have durable buffering, retries, deduplication, and delivery monitoring?
12. Which alerts detect enumeration, bulk exports, offboarded identities, and policy tampering?
13. Does the SIEM correlate vault, IdP, workload, provider, and control-plane events?
14. Are audit sink outages, log tampering, and secret exfiltration rehearsed?
15. Is secret scanning active across application logs, traces, metrics, and audit fixtures?

## 25. Key takeaways

- **Audits record actions, not secrets.** Resource ID, version, actor, action, and outcome usually suffice for investigation.
- **Authentication logs do not replace credential access audits.** Valid logins can still access secrets improperly.
- **Record both successes and failures.** Denied reads, lists, and export attempts can signal active attacks.
- **Separate actor, subject, and workload.** Investigations must show who acted and on whose behalf.
- **Enforce authorization before reading or using credentials.** Auditing does not replace deny-by-default and least privilege.
- **Break-glass requires TTLs, approvals, notifications, and post-reviews.**
- **Audit sinks require separate trust boundaries.** Secret readers must never implicitly hold permission to erase evidence.
- **Protect integrity and delivery.** Dropped, delayed, or tampered events must be detected.
- **Retention must balance investigation and privacy.** Never keep all metadata indefinitely.
- **Correlate events without raw tokens.** Use event IDs, request IDs, workload IDs, and resource versions.

Credential access auditing generates evidence of how authentication assets are used and governed. When events are structured, secret-free, stored independently, and correlated with authentication, authorization, and downstream activity, organizations can detect credential abuse and investigate without increasing exposure of the credentials themselves.
