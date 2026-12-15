# Audit security event

## 1. What must a security event answer?

An **audit security event** is a structured record of a security-relevant activity containing sufficient information for subsequent tracing, inspection, and analysis. In IAM, these activities include authentication, session management, identity changes, granting or revoking permissions, privilege usage, and access policy changes.

For example, a log line like `User updated successfully` fails to show who modified which user, in which tenant, what changed, and which permission authorized the operation. A well-designed audit event clearly expresses these details without putting passwords, tokens, or secrets into logs.

Auditing serves multiple purposes: detecting anomalous behavior, investigating incidents, explaining effective permissions, reconciling changes, and verifying that IAM controls functioned. It is a detection and accountability layer, not a substitute for authorization.

NIST SP 800-92 treats security log management as an end-to-end activity spanning generation, transmission, storage, analysis, and data lifecycle handling. Thus, simply enabling an application logger is only one part of an audit system. [NIST: Guide to Computer Security Log Management](https://csrc.nist.gov/pubs/sp/800/92/final).

## 2. Distinguishing audit logs, technical logs, and business outcomes

| Record type | Primary purpose | Example |
|---|---|---|
| Technical log | Diagnose software operation | Database connection error, request processing time |
| Security audit | Record access-relevant activities and changes | Admin grants a role to a member |
| Business event | Describe changes in business domain | Report approved, order shipped |
| Security alert | Surface detected findings requiring action | Multiple unusual privilege grants in one session |

These types can link together but are not identical. An alert may be derived from multiple audit events. An HTTP `200` response might indicate only that a job was accepted, not prove that an export or permission change completed.

Milestones must be distinguished:

```text
Request received
    -> authorization decision permits or denies
    -> operation executed or not executed
    -> change committed or failed
```

`PERMIT` is an authorization evaluation result, not proof that an assignment was created. If the database fails after Permit, the operation's audit must reflect failure or omit a successful-creation event, depending on event design. Do not use a generic `SUCCESS` label across all milestones.

Similarly, `logout.requested`, `session.revocation.requested`, and `session.revocation.completed` can carry distinct meanings. Event names and outcomes must reflect what the emitting component actually knows.

## 3. IAM activities to consider recording

The catalog should originate from the system model and investigation needs, not merely what default libraries happen to log.

| Event category | Examples | Investigative value |
|---|---|---|
| Authentication | Success, failure, challenge, method used | Reconstruct identity access sequence |
| Enrollment and recovery | Add MFA, change recovery email, credential reset | Detect changes to account control paths |
| Identity lifecycle | Create, suspend, reactivate, terminate membership | Know whether the account was valid at access time |
| Sessions and tokens | Session creation, refresh denied, revocation request | Track usage and session termination |
| Authorization | Create or delete assignment, edit role, change group membership | Explain through which path permissions formed |
| Applications and workloads | Create client, grant consent, add or revoke credential | Identify machine-to-machine access and persistence paths |
| Privileges | Activate temporary privilege, emergency account usage, impersonation | Inspect high-impact operations |
| Policies | Change SSO, federation, access conditions, audit configuration | Detect changes weakening controls |
| Sensitive resources | Export, special data download, denied operations | Reconcile access behavior with permissions and scope |

Do not log only successful activities. Denials, verification failures, or failed changes can indicate unauthorized escalation attempts or automated abuse. Still, classify causes so that every password typo or network glitch is not treated as a confirmed incident.

Service accounts, administrators, monitoring tools, and support accounts must also be included in an appropriate logging model. Labeling a subject as internal does not strip its activities of security significance.

Changing group membership can matter just as much as directly assigning a role. If roles are granted via groups, logging only the assignment table misses the actual path causing permissions to appear or disappear.

## 4. Required fields in an audit event

OWASP recommends application logs include sufficient information on when, where, who, and what occurred. Applications typically know permission and object context that infrastructure logs lack. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

An IAM schema can be standardized as follows:

| Field group | Meaning | Attention points |
|---|---|---|
| `eventId`, `schemaVersion` | Event identifier and schema version | Event ID must remain stable when resending the same event |
| `eventType` | Activity type with consistent semantics | Avoid relying solely on free-form messages |
| `eventTime` | Timestamp when the source observed the activity | Distinguish from ingestion time at the log system |
| `producer` | Service or component generating the event | Source authenticity must be verified |
| `tenantId` | Tenant affected by the operation | Do not read arbitrarily from unverified headers |
| `actor` | Subject performing the operation | Human, workload, or automated system |
| `targetPrincipal` | Affected identity, if any | Differs from actor when administering someone else |
| `resource`, `action` | Related resource and action | Must sufficiently identify the scope of change |
| `authorization` | Authorization decision and related basis | Do not conflate with execution outcome |
| `operationOutcome`, `reasonCode` | Operation result and structured reason | Distinguish denied, failed, and completed |
| `change` | Permitted change details recorded | Keep only needed fields; do not serialize secrets |
| `requestId`, `correlationId` | Link activities across components | Must know which fields are client-supplied |

If an application acts on behalf of a user, preserve the relationship between the executing workload and the initiator or delegated subject. The `producer` field states which service emitted the event; it does not by itself answer who requested the action.

If the caller is not yet authenticated, do not assign the user-entered username as a proven actor. You can store a protected target identifier or a `claimedIdentity` field with clear semantics. Investigations must distinguish verified data from caller-asserted data.

## 5. Example of a role assignment creation event

The following example is an illustrative application schema, not a mandatory format from a specific IAM vendor:

```json
{
  "eventId": "event-713",
  "schemaVersion": "1",
  "eventType": "iam.role_assignment.created",
  "eventTime": "2027-01-10T09:00:00Z",
  "producer": "iam-administration-service",
  "tenantId": "minh-an",
  "actor": {
    "principalId": "admin-17",
    "principalType": "HUMAN"
  },
  "targetPrincipal": {
    "principalId": "employee-93",
    "principalType": "HUMAN"
  },
  "action": "role_assignment:create",
  "resource": {
    "type": "ROLE_ASSIGNMENT",
    "id": "assignment-482"
  },
  "authorization": {
    "decision": "PERMIT",
    "decisionId": "decision-902",
    "policyVersion": "policy-19"
  },
  "operationOutcome": "COMMITTED",
  "change": {
    "before": null,
    "after": {
      "roleId": "project-reader-6",
      "scopeType": "PROJECT",
      "scopeId": "project-41",
      "expiresAt": "2027-02-10T00:00:00Z"
    }
  },
  "requestId": "request-614",
  "correlationId": "workflow-27"
}
```

This event asserts that the assignment was committed in the emitting system. It does not by itself assert that every permission cache has picked up the change or that an external system has synced successfully. If propagation tracking is required, separate evidence or events at the receiving components are needed.

The role ID must link back to the permission definition at the time of the operation. If role definitions can change, role versions or change history help explain actual permissions at that point. Keeping only the current role name can misinterpret historical events.

For credential edits, `change` should describe credential ID, type, and needed status; never record old or new secret values. Do not dump entire user entities into audit logs merely for coding convenience.

## 6. Recording events at the exact execution boundary

Auditing must sit where semantics and operation outcomes are known. A web server knows which URL a request hit, but may not know which project received permissions or whether a transaction committed.

For IAM changes stored in a database, a transactional outbox is one way to couple changes and emitted events. The idea is writing the state change and the outbox record within one transaction, after which a publisher delivers the event once the transaction commits.

```text
Database transaction
  1. Check state and required change conditions.
  2. Create or modify role assignment.
  3. Write success event to outbox.
  4. Commit both change and outbox, or roll back both.

Post-commit publisher
  5. Read outbox, send to audit pipeline.
  6. Retry with the same eventId until appropriate acknowledgment.
```

Illustrative Java pseudocode:

```java
RoleAssignment grantRole(VerifiedActor actor, GrantRoleCommand command) {
    return transactions.execute(() -> {
        grantPolicy.requireAllowedWithCurrentState(actor, command);

        RoleAssignment created = assignments.createValidated(command);

        AuditEvent event = auditEvents.assignmentCreated(
                actor, created, command.requestId());

        auditOutbox.append(event);
        return created;
    });
}
```

This is an illustrative model, not runnable code verbatim. Atomicity exists only when the assignment change and outbox append genuinely share the same transaction scope. Calling a remote log API inside a transaction does not automatically create a safe distributed transaction.

If the transaction rolls back, the success outbox record must roll back too. Events for denied attempts or errors need an appropriate separate write path, since an uncommitted transaction will not persist records written inside it. Avoid emitting success events externally before discovering the business operation failed.

An outbox narrows the gap between commit and event emission, yet does not guarantee the publisher is always running. Monitor backlog, age of unsent events, retries, and unrecoverable failures. If outbox records are purged before delivery or lack reconciliation, evidence can still be lost.

## 7. The audit pipeline must preserve event meaning

```mermaid
flowchart LR
    A[IdP and IAM apps] --> B[Emit event or durable outbox]
    B --> C[Collector verifies source and schema]
    C --> D[Protected audit store]
    D --> E[Search and correlation]
    E --> F[Alerting and investigation]
    F --> G[Response and reconciliation]
```

At the collector, validate the sender source, permitted tenant, schema, and payload size. Do not let a service authorized only to emit events for A self-attach `tenantId=B` to forge evidence or pollute B's data.

Events arriving from clients, external systems, or different trust zones do not inherently carry the same trustworthiness as events emitted by the backend controlling the operation. Store appropriate provenance and verification status rather than silently promoting self-asserted data into internal conclusions.

Pipelines may deliver duplicates during retries. Consumers should deduplicate using the event identifier scoped by verified source namespace or tenant. Arbitrary event IDs chosen by callers should not be used directly to deduplicate other security events.

Do not assume arrival order equals occurrence order. A permission revocation event may arrive before or after related events due to different transport paths. Use timestamps, object versions, correlations, and system state during reconciliation; do not rely solely on log line order.

Schemas should have an evolution policy: field semantics, types, and enums must remain clear. Renaming a field without updating detection rules can leave logs stored while alerts silently stop firing.

## 8. Protecting integrity and access to audit data

Audit data can contain sensitive details on organizational structure, privileges, admin activities, and accessed resources. Protect its confidentiality, integrity, and availability.

**Separate write, read, and admin permissions.** Applications need to emit events without necessarily editing or deleting history. Application operators do not implicitly need permission to wipe the audit store. Querying, exporting, and modifying log config also require appropriate scopes.

**Storage protection.** Mechanisms such as append-only storage, retention locks, isolated replicas, or other system-appropriate measures can be used. Know which privileged accounts can still alter retention, encryption keys, or collection paths.

**Tamper detection.** Hash chains or signatures can help prove certain alterations, provided keys, anchors, and verification procedures are protected. If an attacker can rewrite the whole chain, recompute hashes, and replace the anchor, a hash chain stored in the same location alone is insufficient.

**Preserve investigative metadata.** When exporting events for investigation, record query scope, time range, data source, and export checksums where needed. Checksums verify whether a copy changed after export; they do not by themselves prove the original events told the truth.

**Tenant isolation.** A customer's administrator may view only events within their granted scope. Search engines, audit APIs, and export files must all enforce this boundary; filtering only on the UI page is insufficient.

Encrypting logs at rest does not stop a legitimately authorized account from editing or over-reading data. Authorization and governance design remain separate controls that must be enforced.

## 9. Minimizing sensitive data and preventing log injection

The practical principle is recording enough to explain the activity without logging every visible piece of data. Internal principal IDs can replace emails or full names when direct identifiers are unnecessary.

Never record raw access tokens, refresh tokens, session cookies, passwords, private keys, client secrets, recovery codes, or connection strings containing credentials. For sensitive data needing linkage, consider reference IDs or appropriate pseudonymization; a simple hash of predictable data does not automatically anonymize it.

User-supplied data can contain newlines, delimiters, or content meant to mislead log viewers. Use structured logging and proper serialization, limit field lengths, and handle control characters. If an audit viewer renders HTML, it must still encode output so events cannot become executable content.

An invalid field is not necessarily a reason to drop the entire trail. Replace the malformed field with a safe value, record a validation error code, and retain minimal verified context. However, do not dump raw malicious payloads or secrets into "validation error" details and defeat redaction.

IP addresses, device details, and locations should be collected only per defined needs. When using them to conclude identity or investigate, account for proxies, NAT, shared devices, and the limitations of such data.

## 10. Logging failures must be designed for in advance

Auditing can encounter full disks, lost connectivity, exhausted quotas, schema errors, or stopped publishers. Know what the system will do in each case.

| Situation | Handling strategy to define |
|---|---|
| Remote collector unavailable | Bounded durable buffer or outbox, retries, and alerts |
| Unable to record mandatory event for privileged change | Block or defer the change per defined policy |
| Event fails schema validation | Quarantine safely, retain minimal evidence, and alert producer |
| Duplicate event received | Deduplicate with namespace and monitor retry rates |
| Event volume spike | Backpressure, resource limits, and contract-based prioritization |
| No events from an active source | Check collection pipeline health; do not assume no incidents occurred |

Do not handle every error with `catch`, ignore it, and continue reporting "audit succeeded". For operations requiring guaranteed trails, define the durable acknowledgment point and behavior when that point is not reached.

Conversely, the logging pipeline must not easily exhaust application resources. Use bounded buffers, event size limits, and clear load policies. For event types required to be retained completely, sampling must not silently drop history; if data reduction or gaps occur, provide indicators and reconciliation mechanisms.

Attackers may generate numerous failed requests to flood logs or alerts. Maintain visibility into that sequence while avoiding automated rules that lock other people's accounts based solely on untrusted data.

## 11. From events to detection and investigation

A single event is rarely enough to conclude an account was compromised. Value comes from correlating events with appropriate semantics and timing.

Example of a sequence warranting review:

```text
Change recovery method
    -> add new authentication method
    -> activate privilege
    -> create workload credential
    -> export sensitive data
```

This sequence might have a valid explanation, yet its impact warrants reconciling subject, device, approvals, and related tickets. Do not assume all events came from the same person merely because they share an IP.

Other detection cases include out-of-process privilege escalation, role grants in unusual tenants, changing policies followed by disabling logging, or repeated denials across another customer's objects.

Alerts need an accountable person or system, priority level, supporting data, and response workflow. Closing an alert must include a reason; never delete underlying audit logs just to tidy up an alert dashboard.

Measure latency from event emission to search and alerting, active source ratios, unsent backlogs, parsing errors, lost or duplicate events, and response times. High log volume does not prove strong detection capability.

## 12. Verifying auditing as an IAM control

A verification suite should cover event semantics, durability, and access control:

| Scenario | What to demonstrate |
|---|---|
| Role assignment created successfully | Event accurately identifies actor, target, tenant, scope, and commit outcome |
| Authorization Permit followed by transaction rollback | Not recorded as a committed successful change |
| Denied operation | Appropriate trail exists and reason is not confused with execution error |
| Actor administers someone else | Distinguishes acting principal from affected identity |
| Retry sends the same event | Does not produce duplicate phantom changes in reports or detection rules |
| Producer spoofs tenant or source | Collector and ingest permissions block or quarantine properly |
| Payload contains newlines, HTML, or secrets | Does not forge events, execute content, or leak secrets |
| Collector outage or outbox backlog | No silent event loss; business behavior follows policy |
| Tenant A admin queries tenant B events | Denied at API and export, not only in UI |
| Audit permissions or pipeline config changed | History and alerts match impact level |

Also test querying stored data across operational retention windows, backup restoration, encryption key management, and per-source health monitoring. Retention needs specific goals; keeping everything forever or deleting too early can both increase risk and cost.

An IAM audit system delivers value when it records the truth known to the source component, preserves subject and scope context, carries trustworthy events through an observable pipeline, and enables authorized personnel to use the evidence. Quality does not lie in log line counts, but in the ability to explain who did what, under which permissions, with what outcome, and what requires follow-up.
