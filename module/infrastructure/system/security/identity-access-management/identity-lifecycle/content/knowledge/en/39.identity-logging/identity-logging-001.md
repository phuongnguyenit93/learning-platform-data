# Identity event – identity events in IAM Identity Lifecycle

## Learning objectives

After this lesson, learners can:

- Explain an **identity event** and distinguish it from identity state, change requests, commands, technical logs, audit records, and security alerts.
- Identify key events across **Joiner–Mover–Leaver (JML)**, identity proofing, account provisioning/deprovisioning, access approvals, authentication, SSO, SCIM, and access reviews.
- Design an **event envelope and payload** containing subject, actor, issuer, authoritative source, tenant/relationship, event ID, timestamps, policy/schema version, correlation/causation IDs, and outcome status.
- Describe an architecture to ingest, normalize, authenticate, store, distribute, process, and reconcile identity events across HRIS, IdP, IGA, directories, SaaS, and resource APIs.
- Handle **duplicates, replays, out-of-order delivery, delayed HRIS events, race conditions, clock skew, partial failures, and eventual consistency** without recreating revoked permissions.
- Understand why **an emitted event does not mean the target has applied the change**, distinguishing requested, accepted, applied, observed, and verified.
- Organize auditing and detection for **sign-ins, MFA, resets, session revocation, role changes, privileged access, and robot/service accounts** with PII and secrets protection principles.
- Relate identity events to **IdP, SSO, OAuth/OIDC, SAML, SCIM, RBAC/ABAC/PBAC, PAM, service accounts, and identity lifecycle auditing**.
- Apply Java/Spring models, analytical queries, test matrices, and operational metrics to reduce **residual access**.

## 1. What is an identity event?

An **identity event** is a structured record representing **an occurrence related to an identity, employment relationship, account state, credentials, entitlements, or access activity that happened or was observed** within the Identity and Access Management (IAM) ecosystem.

Examples:

- HRIS records a new employee starting work.
- HR changes a manager or department.
- IdP confirms a successful login with MFA.
- IGA approves an entitlement addition request.
- A SCIM connector reports a user was created in SaaS.
- A target system detects an admin role still present after a user leaves.
- Security requests revoking all sessions due to suspected credential compromise.
- A resource owner revokes access during an access recertification campaign.
- A workload/service principal changes owner, rotates credentials, or is decommissioned.

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, identity events are the nexus connecting the **Joiner–Mover–Leaver** chain: from **identity verification and establishment**, **account/entitlement provisioning**, **authentication and permission usage**, and **role changes** to **revocation, auditing, and preventing residual access**. **HRIS, IdP/SSO, SCIM/API, RBAC/ABAC/PBAC, directories, PAM, and service identities** can all produce or consume relevant events.

### 1.1. Business-oriented example

~~~text
Dec 01:
  HRIS: employee-1042 joined Sales (effective)
  IGA: create identity person-1042
  IdP: create account and MFA enrollment
  SCIM: provision SaaS CRM account
  CRM: confirm role SalesReader is effective

Dec 15:
  HRIS: employee-1042 moved Sales -> Finance
  IGA: recalculate desired entitlements
  CRM: revoke SalesReader
  ERP: grant FinanceReader after approval
  Reconciliation: compare observed vs desired rights

Mar 31:
  HRIS: employee-1042 left company
  IdP: block new logins, revoke sessions/grants
  CRM/ERP: disable account and remove entitlements
  PAM/VPN: terminate sessions if applicable
  Reconciliation: detect and remediate residual access
~~~

Each line may be a **different event**, emitted by a **different source**, at a **different time**, with different levels of certainty. Never collapse all of them into a single "onboarding/offboarding complete" flag if target systems have not verified the result.

### 1.2. An event record has two values

- **Operational value:** triggers provisioning/deprovisioning workflows, refreshes policies, or invalidates sessions.
- **Evidentiary value:** indicates who/what occurred, based on which source, where, and with what result for investigation and auditing.

Not every event needs to alter permissions; a failed login event may be used solely for **security detection**, whereas an HRIS Leaver event may trigger **deprovisioning**.

## 2. Distinguishing event, state, command, log, and audit evidence

| Concept | Question answered | Example | Key note |
| --- | --- | --- | --- |
| **Identity event** | What occurred or was observed? | `identity.relationship.changed` | Event-shaped data with source, time, and identity |
| **Current state** | What state is the identity currently in? | `employmentStatus=INACTIVE` | Aggregated state that can change over time |
| **Command/request** | What do we want the system to do? | `DisableAccountRequested` | Does not prove the target disabled it |
| **Business decision** | Who decided to grant/keep/revoke access? | `AccessRequestApproved` | Does not prove the permission is effective |
| **Execution outcome** | What did the target do? | `AccountDisabled` | Requires a target source or trusted readback |
| **Technical log** | What operation/error did software record? | `SCIM PATCH returned 503` | May only describe a retry, not business state |
| **Audit record** | Traceable evidence of action and outcome? | Actor, action, policy, outcome | Requires integrity, retention, and access control |
| **Security alert** | What signal was assessed as risky? | `ImpossibleTravelDetected` | Result of analysis, not necessarily an attack |
| **Integration message** | Data transmitted via a broker? | Kafka record | Not every message is a fact that happened |

### 2.1. "Requested" differs from "applied"

~~~text
AccessRevocationRequested
  != AccessRevocationApproved
  != TargetEntitlementRemoveSent
  != TargetEntitlementRemoved
  != EffectiveAccessDenied
~~~

For example, `SCIM request accepted` may only mean the connector received the command. Access at the target can still be **ACTIVE** due to queues, errors, caches, or still-valid sessions.

### 2.2. An event is a fact, not a wish

Name events to reflect **what has been confirmed**:

- `account.disable.requested` – the request was recorded.
- `account.disable.applied` – an authoritative system confirmed the change.
- `account.access.denied.verified` – verified at the PEP that access is denied.

Do not use `AccountDisabled` for an event that was only pushed to a queue.

### 2.3. Event sourcing vs. event logging

**Event sourcing** is an architectural choice in which system state can be rebuilt by processing a stream of domain events. **Identity logging** does not mandate event sourcing: many IAM systems store current state in a DB/IdP and emit events for workflows and auditing.

Regardless of architecture, audit and security logs still require **integrity protection and policy-based retention**; an event-sourced DB does not automatically satisfy all of these requirements.

## 3. Who produces, who consumes, and who has authority?

An identity event must always have a **producer** and may have multiple **consumers**.

| Producer | Typical events | Consumer |
| --- | --- | --- |
| **HRIS/HR feed** | Hire, effective start, move, terminate, leave of absence | IGA, identity registry |
| **Identity proofing** | Evidence verified, verification failed, identity link established | IGA, IdP |
| **IdP/Directory** | Account created/disabled, login/MFA, password reset, group change | SIEM, applications, IGA |
| **IGA/Access governance** | Access request/approval, recertification decision, SoD exception | Provisioning, PDP, audit |
| **SCIM/target connector** | Provision attempt, applied, failed, reconciliation drift | IGA, monitoring |
| **Resource API/PEP** | Access permitted/denied, session revoked, privileged action | SIEM, anomaly detection |
| **PAM/JIT** | Privilege activated, session opened/terminated | SOC, compliance |
| **Workload registry** | Service principal created, rotated, owner changed, retired | Cloud IAM, secret manager |
| **Security response** | Account blocked, credential compromised, session revoke commanded | IdP, PEP, IAM |
| **Audit/reconciliation** | Orphan account found, unexpected entitlement observed | Governance, remediation |

### 3.1. Being able to emit an event does not make a producer the source of truth

For example, a SaaS log showing `department=Finance` may just be a copy from HRIS. **HRIS** is the authoritative source for employment relationships by design, whereas **SaaS** is authoritative for its own actual roles and accounts.

A **source-of-authority matrix** is needed: which field is trusted from which source, conflict precedence, and who is permitted to modify it.

### 3.2. Consumers cannot elevate their own authority

An application receiving a `managerChanged` event is not automatically granted permission to edit every account. Consumers must have their own **service identity, authorization, and scope** to update target systems.

### 3.3. An event about a subject may be executed by someone else

In `PrivilegedRoleAssigned`:

- **Subject:** person/robot granted the role.
- **Actor:** administrator, approval workflow, or service principal executing it.
- **Resource:** role and target system.
- **Source authority:** who has authority to permit the change.

Recording the actor in the subject field destroys traceability of abuse.

## 4. Classifying identity events

Identity events can be classified by **business domain, identity lifecycle, authentication, authorization, control activities, and execution status**.

### 4.1. Proposed taxonomy

| Category | Illustrative events | Common actions |
| --- | --- | --- |
| **Identity lifecycle** | `identity.joiner.effective`, `identity.mover.effective`, `identity.leaver.effective` | Provision/recalculate/revoke |
| **Identity proofing** | `identity.proofing.completed`, `identity.proofing.failed` | Block/allow onboarding per policy |
| **Identity linking** | `identity.link.created`, `identity.link.conflict.detected` | Map HRIS/IdP/SaaS accounts |
| **Account lifecycle** | `account.created`, `account.disabled`, `account.deleted` | Update inventory/target |
| **Authentication** | `authentication.succeeded`, `authentication.failed` | Audit/detection |
| **MFA/credential** | `mfa.factor.enrolled`, `credential.rotated`, `credential.compromised` | Step-up, alert, revoke |
| **SSO/federation** | `federation.trust.changed`, `sso.session.established` | Review trust/sessions |
| **Authorization** | `entitlement.granted`, `entitlement.removed`, `policy.changed` | PDP/PEP refresh |
| **Access approval** | `access.request.approved`, `access.request.rejected` | Provision/notify |
| **Recertification** | `access.certified`, `access.revoke.decided` | Remediation |
| **Privileged access** | `pam.elevation.activated`, `pam.session.closed` | JIT/session handling |
| **Session/token** | `session.revocation.requested`, `session.revocation.applied` | Invalidate sessions/grants |
| **Non-human identity** | `workload.created`, `service.credential.rotated`, `robot.retired` | Trust/secret/role lifecycle |
| **Reconciliation** | `access.drift.detected`, `access.removal.verified` | Remediate/report |
| **Security incident** | `identity.security.blocked`, `identity.takeover.suspected` | Containment |
| **Process observability** | `provisioning.retry.scheduled`, `connector.failed` | Ops/alert |

Names in the table are **illustrative conventions**. Vendors do not share a single set of event names. Build a **versioned canonical mapping** to prevent semantic confusion.

### 4.2. Separate outcome from event type when appropriate

One system may emit:

~~~json
{
  "eventType": "authentication.attempted",
  "outcome": "DENY",
  "reasonCode": "INVALID_CREDENTIAL"
}
~~~

Another system may separate `authentication.succeeded` and `authentication.failed`. Both approaches are valid as long as **schema, outcome, reason, and timestamps** are clear and consistent.

### 4.3. Do not use one event for two opposite behaviors

If `account.updated` can mean either changing a display name or disabling an account, consumers should not infer permissions from a generic event name without inspecting **changed fields, authoritative state, and relationship**.

## 5. Mapping events to Joiner–Mover–Leaver

| JML | Trusted input event | Desired state | Outcome events to observe |
| --- | --- | --- | --- |
| **Joiner** | `employment.start.effective` | Identity ACTIVE, baseline rights per approval | Account provisioned, auth enrollment, grants verified |
| **Mover** | `employment.role.changed` | Old access revoked, new conditional access granted | Old grants removed, new grants applied, SoD checked |
| **Leaver** | `employment.end.effective` | Rights blocked per relationship, sessions closed | IdP blocked, SCIM disabled, PAM sessions terminated, access denied |
| **Leave of absence** | `employment.leave.started` | Suspend/limit rights per policy | Suspensions applied/verified |
| **Rehire** | `employment.rehire.effective` | Re-evaluate new rights, do not blindly reactivate | New provisioning, old grants not revived |
| **Transfer across legal entities** | `relationship.ended` + `relationship.started` | New tenant/role boundaries | Cross-tenant grants reconciled |

**JML is a business model; event semantics depend on data sources and policy.** An "HRIS record created" event does not itself prove the person has reached their start date and is eligible for production access.

### 5.1. Distinguish effective events from observed events

For example, HRIS enters a termination decision on Nov 20 with an effective date of Nov 30. If a consumer mistakes `recordUpdatedAt` for the time to revoke immediately, it may lock the account ahead of schedule.

Conversely, if a Leaver event is emitted late after `effectiveAt`, the system must **inspect actions taken during the lag window** and remediate residual access accordingly.

### 5.2. Policies must bind to the employment relationship

An identity may hold multiple contracts/tenants. `relationship.ended` for contract A does not necessarily mean **the entire identity** has ended all relationships.

Mapping from **identityId + relationshipId + tenantId + entitlement provenance** is needed to accurately determine which rights must be processed.

## 6. Overall identity event pipeline

~~~mermaid
flowchart LR
    HR["HRIS / Identity proofing"] --> ING["Event ingestion"]
    IDP["IdP / SSO / Directory"] --> ING
    IGA["IGA / Approval / PAM"] --> ING
    TGT["SCIM / SaaS / Cloud / Workload"] --> ING
    ING --> VAL["Validate source, schema, identity, authority"]
    VAL --> NORM["Normalize + enrich trusted context"]
    NORM --> EVENT["Durable event store / broker"]
    EVENT --> WORK["Lifecycle / provisioning workflows"]
    EVENT --> SIEM["SIEM / security detection"]
    EVENT --> AUD["Controlled audit evidence"]
    WORK --> PEP["Target systems / PEP"]
    PEP --> RECON["Observed state + reconciliation"]
    RECON --> EVENT
~~~

### 6.1. What each step does

1. **Ingest:** receive events via webhooks, CDC, message bus, API polling, or connectors.
2. **Authenticate producer:** verify mTLS/service identity, signatures, issuer, and permission to emit the event.
3. **Validate:** schema, tenant, required fields, timestamp formats, event ID, and trustworthiness.
4. **Normalize:** translate vendor-specific events into the defined canonical model.
5. **Enrich:** join identity/relationship/resource data from trusted registries, recording provenance.
6. **Persist:** store securely and publish to the distribution layer with appropriate retention and availability.
7. **Process:** the lifecycle engine handles state transitions or generates commands.
8. **Enforce:** IdP/SCIM/PAM/APIs execute changes per policy.
9. **Observe:** read results back from target systems and verify effective access.
10. **Audit/reconcile:** retain evidence, alert on drift, and manage exceptions.

### 6.2. Event fan-out is not automatically a distributed transaction

A Leaver event may fan out to IdP, SaaS, VPN, and PAM. IdP may succeed while SaaS returns 503. There is no basis to mark **all revoked** merely because the broker delivered the event.

### 6.3. Separate control plane and data plane

- **Control plane:** records events, decides access, sends commands, updates grants.
- **Data plane:** endpoints/resources/sessions actually return `PERMIT` or `DENY`.
- **Verification plane:** performs readbacks and controlled effective-access checks.

For high-risk operations, data-plane evidence is required rather than just message receipt.

## 7. What fields does a canonical event envelope need?

A good event model separates **envelope metadata** from **event-type-specific payload**.

| Field | Example | Meaning |
| --- | --- | --- |
| **eventId** | `evt-20261123-1042-9` | Unique ID within scope for deduplication |
| **eventType** | `identity.relationship.ended` | Semantic event name |
| **schemaVersion** | `2` | Rules for interpreting payload |
| **sourceSystem** | `hris-core` | Producer source, not just a URL |
| **sourceEventId** | `hr-termination-1881` | Original ID for traceability |
| **tenantId** | `tenant-a` | Data boundary |
| **identityId** | `person-1042` | Canonical internal ID of subject |
| **relationshipId** | `employment-A-1042` | Related employment relationship |
| **actorRef** | `hris-sync` | Who/what caused the event |
| **subjectRef** | `person-1042` | Target subject affected |
| **occurredAt** | Timestamp | When the event occurred at source |
| **effectiveAt** | Timestamp | When the change must take business effect |
| **ingestedAt** | Timestamp | When the system received the event |
| **correlationId** | `jml-flow-5561` | Groups events of the same workflow |
| **causationId** | `evt-origin-01` | Direct event/command causing this event |
| **aggregateVersion** | `42` | Ordering version of identity/relationship state |
| **policyVersion** | `jml-access-v6` | Policy applied at decision time |
| **outcome/status** | `APPLIED`, `DENIED` | Result if the event describes execution |
| **payload** | Event-specific object | Dedicated event data |
| **classification** | `INTERNAL_SENSITIVE` | Routing/retention/masking |
| **traceRef** | `trace-9921` | Technical correlation, never a credential |

**Not every event needs every field.** For example, an authentication failure may not yet link to a real `identityId`; never assert a definite identity from an invalid typed username.

### 7.1. Event ID and aggregate version have different roles

- `eventId` detects **duplicate messages**.
- `aggregateVersion` determines **state update ordering** for an identity/relationship.
- `correlationId` links events in the same business workflow.
- `causationId` identifies the **direct source** leading to the event.
- `traceId` supports technical call observability, not business event identity.

A design containing only `timestamp` and `email` struggles to guarantee ordering, provenance, and replay protection.

## 8. Joiner–Mover–Leaver identity event examples

### 8.1. Illustrative Joiner event

~~~json
{
  "eventId": "evt-joiner-1001",
  "eventType": "identity.relationship.started",
  "schemaVersion": 2,
  "sourceSystem": "hris-core",
  "sourceEventId": "employment-event-882",
  "tenantId": "tenant-a",
  "subject": {
    "identityId": "person-1042",
    "relationshipId": "employment-A-1042"
  },
  "actor": {
    "type": "SYSTEM",
    "principalId": "hris-lifecycle-adapter"
  },
  "occurredAt": "2026-11-23T09:00:00+07:00",
  "effectiveAt": "2026-12-01T08:00:00+07:00",
  "aggregateVersion": 1,
  "correlationId": "jml-1042",
  "payload": {
    "relationshipStatus": "PENDING_START",
    "workerType": "EMPLOYEE",
    "managerIdentityId": "person-501",
    "organizationalUnitId": "sales"
  }
}
~~~

**Values are illustrative.** `relationshipStatus=PENDING_START` is the source state at event time, distinct from the future Joiner effective time. Consumers should not auto-grant production roles before `effectiveAt` unless policy permits.

### 8.2. Illustrative Mover event

~~~json
{
  "eventId": "evt-mover-1002",
  "eventType": "identity.relationship.changed",
  "schemaVersion": 2,
  "sourceSystem": "hris-core",
  "subject": {
    "identityId": "person-1042",
    "relationshipId": "employment-A-1042"
  },
  "tenantId": "tenant-a",
  "occurredAt": "2026-12-10T13:00:00+07:00",
  "effectiveAt": "2026-12-15T00:00:00+07:00",
  "aggregateVersion": 2,
  "correlationId": "jml-1042-mover",
  "payload": {
    "changedFields": ["organizationalUnitId", "managerIdentityId"],
    "previous": {
      "organizationalUnitId": "sales",
      "managerIdentityId": "person-501"
    },
    "current": {
      "organizationalUnitId": "finance",
      "managerIdentityId": "person-608"
    }
  }
}
~~~

Some organizations avoid putting PII inside `previous/current` on a broad message bus; they can store **field codes and references to an access-controlled data store** instead of full values.

### 8.3. Illustrative Leaver event

~~~json
{
  "eventId": "evt-leaver-1003",
  "eventType": "identity.relationship.ended",
  "schemaVersion": 2,
  "sourceSystem": "hris-core",
  "subject": {
    "identityId": "person-1042",
    "relationshipId": "employment-A-1042"
  },
  "tenantId": "tenant-a",
  "occurredAt": "2027-03-25T16:00:00+07:00",
  "effectiveAt": "2027-03-31T18:00:00+07:00",
  "aggregateVersion": 3,
  "correlationId": "jml-1042-leaver",
  "payload": {
    "reasonCode": "CONTRACT_END",
    "newRelationshipStatus": "TERMINATED"
  }
}
~~~

Data excludes passwords, tokens, personal ID numbers, and unnecessary sensitive information.

### 8.4. A Leaver event is not a revocation outcome

Consumers receiving `identity.relationship.ended` must initiate or execute a **revoke workflow** aligned with the effective time, then wait for events such as `account.disabled`, `entitlement.removed`, `session.revocation.applied`, and `effective.access.denied`.

## 9. Identity linking: do not use email as the sole key

One identity can appear differently across HRIS, IdP, directories, SaaS, and cloud IAM.

~~~text
HRIS: employeeId = emp-1042
Identity registry: identityId = person-1042
IdP: issuer + sub = https://idp.example.invalid + 00a18f...
AD: objectGUID / immutableId
CRM: targetAccountId = crm-user-722
Cloud: principal object ID = cloud-principal-882
~~~

### 9.1. Identity linking rules

- Use a **stable subject identifier** appropriate per source, e.g., OIDC issuer + subject, or target object ID.
- Separate **human identity** from **employment relationship**.
- Never treat `email`, `displayName`, or `username` as permanent identifiers.
- Protect the mapping table and identity merge/split processes.
- When mapping is uncertain, emit `IDENTITY_LINK_CONFLICT` for review rather than guessing.
- Record provenance: mapping source, verification time, policy, and approver/method.

### 9.2. Failed login events may have an unknown subject

A login attempt using username `admin@example.invalid` does not prove the account owner performed the action. Logs must separate **asserted identifier** from **resolved identity**, with an appropriate confidence level.

### 9.3. Identity merges must not erase history

If two accounts are determined to belong to the same person, original audits must preserve **original subject references** and event linking. Never rewrite all historical events to a new name/ID and lose the trail as it stood at event time.

## 10. Four timestamps and their meanings

IAM systems routinely receive events with **latency**, including changes entered in advance or retroactively.

| Timestamp | Question answered | Example |
| --- | --- | --- |
| **occurredAt** | When was the event recorded at source? | HR entered change at 14:00 |
| **effectiveAt** | When must the business change take effect? | New role effective Dec 01 |
| **ingestedAt** | When did the pipeline receive the event? | Webhook received at 14:03 |
| **processedAt** | When did the consumer finish processing? | IGA computed rights at 14:04 |
| **observedAt** | When was the target system read/observed? | SaaS role scan at 14:06 |
| **verifiedAt** | When was the outcome verified against criteria? | PEP deny confirmed at 14:07 |

Not every event requires all six timestamps. **What matters is never conflating their meanings.**

### 10.1. Effective time can be in the future

If HRIS notifies of a Mover on Nov 20 effective Dec 01, IGA should schedule per policy rather than removing rights immediately upon ingestion.

### 10.2. Effective time in the past

If HRIS emits a Leaver late after the effective date, the system must:

- Converge current state to policy as promptly as feasible.
- Audit API activity, sessions, and role changes after `effectiveAt`.
- Record **lag** and open an exception/incident if sensitive rights persisted.
- Never alter `occurredAt` to hide late event receipt.

### 10.3. Timezones, clock skew, and ordering

Store timestamps with explicit timezone/UTC format, synchronize clocks, and define source reliability. Do not build **event-order guarantees** solely on clocks across unsynchronized hosts. Prefer **source sequence/aggregate version** when available.

## 11. Event versioning, schema evolution, and compatibility

Identity schemas evolve as `relationshipId`, multi-tenancy, credential sources, or new account types are added. If a consumer misinterprets a version, an event can lead to granting wrong access.

### 11.1. Principles

- Maintain explicit `schemaVersion` and a schema registry/contract.
- Distinguish **event type version** from **identity aggregate version**.
- Add optional fields with clear defaults/semantics when compatible.
- Changes to permission or status semantics must **be versioned/migrated**, never silently redefined.
- Test **producer/consumer compatibility** before rollout.
- Enforce validation at ingress; route malformed messages to **quarantine/dead-letter**, never auto-applying privilege changes.
- Preserve sufficient provenance for **controlled replay** without misinterpreting historical schemas.

### 11.2. New fields can impact safety

For example, schema v1 lacked `tenantId`, and v2 added it. A v1 consumer might treat the event as organization-wide, whereas a v2 consumer scopes it only to `tenant-a`.

When changing schemas, specify **how missing fields are handled**. For sensitive grants/revocations, a missing tenant must never act as a wildcard.

### 11.3. Schema validation does not prove authenticity

Valid JSON can still be a **forged event** if the producer is unauthenticated. Validate **producer identity, signature/channel, actor authority, and semantics**.

## 12. Event ordering, duplicates, and idempotency

Message brokers, webhooks, and connectors can deliver **duplicates**, **late arrivals**, **out-of-order events**, or **retries** after timeouts.

### 12.1. Dangerous out-of-order example

~~~text
v10: employee ACTIVE in Sales
v11: employee MOVER to Finance
v12: employee LEAVER

Delivery:
  Consumer processes v12 first.
  Later receives v10 and v11 due to retries.

If consumer applies the last-received event:
  -> A Leaver can have permissions reactivated.
~~~

### 12.2. Safety rules

- Deduplicate by **source + event ID** within a defined scope.
- Enforce **monotonic state/version** for the same identity/relationship.
- Reject/quarantine stale updates that would downgrade security state.
- Use idempotent commands when provisioning/revoking accounts and roles.
- Never infer end-to-end exactly-once semantics from broker features alone.
- Separate a **legitimate new relationship** from old events: rehires require a new lifecycle record/approval.
- For missing events, **fetch an authoritative current snapshot** and reconcile, rather than guessing skipped steps.

### 12.3. Replay data is not live events

If replaying audit events to rebuild dashboards, operational provisioning consumers must not **re-execute external provisioning** without guards. Separate replay modes, permissions, and side effects.

### 12.4. Deduplication keys should not rely solely on email and timestamp

Two events from two tenants or two relationships can happen in the same second. Use **issuer/source system, event ID, and business aggregate** to avoid colliding distinct events.

## 13. Transactional outbox and reliability of emitted events

A service may both update a DB and need to publish an event. If the two operations are not atomic, these failures can occur:

- DB changed account state, yet the event was never emitted.
- Event emitted, then DB rolled back.
- Event sent twice due to producer retries.

### 13.1. Transactional outbox pattern

~~~mermaid
sequenceDiagram
    autonumber
    participant API as Identity lifecycle service
    participant DB as State database + outbox
    participant PUB as Outbox dispatcher
    participant BUS as Trusted event broker
    participant CON as Consumer / Connector
    participant AUD as Audit / Reconciliation

    API->>DB: Transaction: update state + append outbox
    DB-->>API: Commit
    PUB->>DB: Read pending outbox
    PUB->>BUS: Publish event with stable eventId
    BUS-->>PUB: Delivery acknowledgement
    PUB->>DB: Mark dispatch progress
    BUS->>CON: Deliver (may duplicate)
    CON->>CON: Validate, dedup, version guard
    CON->>AUD: Applied outcome + observed state
~~~

### 13.2. Key aspects of the outbox

- State updates and outbox records are written in the **same local transaction** when supported by the architecture.
- Dispatchers may retry, so consumers must be **idempotent**.
- Event IDs remain stable across retries.
- Monitor **outbox backlog, dead letters, and poison messages**.
- Never publish directly to the bus before DB commit and assume consistency.
- Outbox does not automatically turn SCIM/SaaS targets into **a global atomic transaction**.

### 13.3. Outbox does not replace readback

A consumer emitting `AccountDisabled` after sending SCIM PATCH still needs to verify the target actually disabled the account or resources deny access, depending on risk. **Delivery success differs from applied and effective state.**

## 14. Event fan-out, workflows, and responsibilities

One HRIS Mover can impact multiple targets:

~~~text
HRIS Mover event
  -> Identity registry updates relationship/manager
  -> IGA recalculates desired access
  -> Remove old organizational roles
  -> Request approval for new sensitive grants
  -> Update IdP groups and SaaS SCIM assignments
  -> Update ABAC subject attributes / policy caches
  -> Revoke stale sessions or prompt reauthentication
  -> Reconcile target entitlements
~~~

### 14.1. Do not blindly grant first and revoke old access later

When an SoD conflict exists, temporarily holding both Sales admin and Finance approver may be disallowed. Define **revoke-first/approve-then-grant** or risk-based transition rules with versioning and exceptions.

### 14.2. Consumers must understand business semantics

An `employee.department.changed` event is insufficient to infer every entitlement alone. IAM needs **role mappings, ownership, policies, approvals, relationship status, and resource classification**.

### 14.3. Idempotency differs from rollback

Retrying a role grant request should not create duplicates; however, if the wrong role was previously granted, idempotency alone does not fix the error. **Compensating actions, revocation, auditing, and reviews** are needed.

### 14.4. Processing outcome classification

| Status | Meaning |
| --- | --- |
| **RECEIVED** | System received the message |
| **VALIDATED** | Source/schema/identity passed checks |
| **DECISION_MADE** | Policy computed the desired change |
| **COMMAND_QUEUED** | Target change request created |
| **COMMAND_SENT** | Dispatched to connector/API |
| **APPLIED** | Target confirmed application |
| **VERIFIED** | Observed/effective state satisfies policy |
| **PARTIAL** | Some targets succeeded |
| **UNKNOWN** | Not yet verifiable |
| **FAILED** | Definite failure needing handling |
| **EXCEPTION** | Managed risk/exception |

Event-processing status **differs** from account or relationship state; a `Leaver` event remains a fact even when target provisioning fails.

## 15. Business events, security events, and target actions

A well-designed IAM flow typically produces **multiple events for a single change**.

### 15.1. Complete example sequence

~~~text
IdentityRelationshipEnded
  source = HRIS
  effectiveAt = 18:00

AccessRecalculationCompleted
  source = IGA
  desired = no grants tied to ended relationship

SessionRevocationRequested
  source = IAM security coordinator
  targets = IdP, app, VPN

TargetAccountDisableRequested
  source = provisioning coordinator
  target = SaaS CRM

TargetAccountDisabled
  source = CRM or trusted connector readback

EffectiveAccessDenied
  source = CRM PEP / trusted verification

ReconciliationCompleted
  source = governance
  result = MATCH or RESIDUAL_ACCESS
~~~

### 15.2. Audits must retain failures too

If `SCIM PATCH 503` or an identity mapping conflict prevents Leaver execution, that is **more important than a green success dashboard**. Retain error class, retry count, target, correlation, and owner, without logging raw access tokens or credentials.

### 15.3. One event can trigger broader investigation

Enrolling a new MFA factor right before granting an admin role and exporting sensitive data may be **normal or suspicious**. SIEM needs multi-event correlation; never conclude account takeover from a single isolated signal.

## 16. Identity proofing and identity verification events

**Identity proofing** is the process of verifying that an identity is accurately bound to the right subject and trusted identity source before granting risk-appropriate access.

### 16.1. Typical events

| Event | Meaning | Usage |
| --- | --- | --- |
| **ProofingStarted** | Verification process initiated | Track workflow |
| **EvidenceReceived** | System received evidence | Do not treat as verified |
| **EvidenceCheckFailed** | Evidence failed a check step | Escalation/fraud review |
| **IdentityVerified** | Assurance level concluded per policy | Precondition for account provisioning |
| **IdentityLinkEstablished** | Bound source identity to canonical `identityId` | Prevent duplicates |
| **IdentityLinkDisputed** | Conflicting mapping detected | Pause sensitive grants |
| **RecoveryIdentityVerified** | Verified person requesting access recovery | Credential reset workflow |

### 16.2. Audit data to retain

Retain **method/proofing workflow reference, outcome, assurance level if any, source, deciding person/system, timestamp, policy, and protected evidence pointer**.

Do not broadcast **ID document photos, national ID numbers, biometrics, scans, or selfies** onto a general event bus. If evidence retention is required, store it in a specialized access-controlled vault and pass **references/opaque IDs**.

### 16.3. Proofing events do not automatically authorize all permissions

A person whose identity has been verified still requires **authorization based on relationship, role, approval, resource, and policy**. `IdentityVerified` must never be interpreted as `AssignAllBaselineRoles` while the relationship is not yet `ACTIVE`.

### 16.4. Detecting identity collisions

If an HRIS event and a SaaS event share the same email yet differ in object ID, the pipeline should emit a **mapping conflict** rather than silently merging two accounts. A wrong merge can cause a Leaver to revoke another person's access or a Joiner to inherit old permissions.

## 17. Joiner events: from HRIS to effective permissions

A valid Joiner can generate a multi-tier event sequence.

~~~mermaid
sequenceDiagram
    autonumber
    participant HR as HRIS
    participant IAM as Identity registry / IGA
    participant GOV as Policy / Approval
    participant IDP as IdP
    participant SAAS as SCIM SaaS
    participant REC as Reconciliation

    HR->>IAM: RelationshipStarted event (effectiveAt)
    IAM->>IAM: Validate identity/relationship and version
    IAM->>GOV: Resolve baseline rights and risk
    GOV-->>IAM: Desired permissions / approval requirement
    IAM->>IDP: Create account / assign allowed group
    IDP-->>IAM: Account created or failure
    IAM->>SAAS: Provision targeted account/entitlement
    SAAS-->>IAM: Applied / async pending
    IAM->>REC: Expected state + event lineage
    REC->>IDP: Readback account and groups
    REC->>SAAS: Readback account and roles
    REC-->>IAM: MATCH / MISSING / EXCESS / UNKNOWN
~~~

### 17.1. Distinct milestones

- `HRRecordCreated`: HR profile exists.
- `RelationshipEffective`: effective start date reached per policy.
- `AccountProvisionRequested`: IGA decided to provision.
- `IdPAccountCreated`: account created in IdP.
- `CredentialEnrollmentCompleted`: user completed authenticator enrollment.
- `TargetEntitlementGranted`: target reported permission added.
- `AccessProvisionVerified`: reconciliation confirmed scope.

Do not use the first event to report **onboarding complete**.

### 17.2. If a Joiner is canceled

HRIS may emit `StartCancelled` before the effective date. Workflows must cancel pending commands, revoke preboarding sessions/credentials, remove created accounts, and block replay of old Joiner events.

### 17.3. Idempotent creation

Sending a Joiner event twice must not create two identities or two SaaS accounts. Consumers should use **authoritative relationship key + source event ID + current-state guard**.

### 17.4. Never grant access based on display name

A Joiner sharing the name of a departed employee must never inherit old local accounts or roles via username collision. Enforce stable identity linking and lifecycle policies.

## 18. Mover events: attribute changes and entitlement provenance

**Mover** is complex because some old rights must be removed, some new rights require approval, and some shared baseline rights remain.

### 18.1. Example: transfer from Sales to Finance

~~~text
HRIS source:
  relationshipId = employment-A-1042
  aggregateVersion = 17
  previousOrgUnit = Sales
  newOrgUnit = Finance
  effectiveAt = 2026-12-15T00:00:00+07:00

IGA desired:
  remove CRM.SalesDiscountApprove
  retain corporate-email/basic VPN
  request Finance.ReportRead approval
  deny combined SalesApprove + FinancePayApprove (SoD)
~~~

### 18.2. Events vs. decisions

- HRIS emits an event that **job attributes changed**.
- IGA computes **desired entitlements** per current role mapping.
- Resource owners approve if new rights are sensitive.
- Connectors emit **grant/revoke outcome** events.
- PEP enforces current rights; stale JWT/group claims in sessions may require refresh/revocation.
- Reconciliation verifies excess rights are gone.

### 18.3. Preventing privilege accumulation

If an `OrgUnitChanged` event causes consumers only to add Finance access without removing Sales, users accumulate privileges. Maintain **provenance for each entitlement**: which baseline role, approval, and relationship granted it, and whether another valid basis still justifies keeping it.

### 18.4. Events arriving before `effectiveAt`

New desired state may be scheduled without activating permissions early. If a handover overlap is needed, enforce a **policy-approved time-bound overlap** with SoD checks.

### 18.5. Events arriving out of order

If Mover v17 arrives after Leaver v18, do not reopen roles when v18 is already the authoritative current state. Consumers handle stale updates and reconcile.

## 19. Leaver events: from decision to blocked access

Leaver is the clearest illustration of the gap between **an emitted event** and **access losing effectiveness**.

### 19.1. Target sequence

~~~text
HRIS termination event
  -> Validate relationship identity and effectiveAt
  -> IAM mark relationship no longer eligible
  -> IdP block new authentication where required
  -> Revoke IdP/SSO sessions and refresh grants
  -> SCIM/API disable target accounts and remove roles
  -> PAM/VPN/SSH terminate privileged sessions
  -> Revoke delegated access and relevant credentials
  -> Reconcile target effective access
  -> Close or manage residual exceptions
~~~

### 19.2. Do not treat SCIM status as complete proof

A SaaS app may return `active=false`, yet issued session cookies or API tokens remain valid. Require readback and policies covering **session revocation, token expiry/introspection, resource PEPs, and local roles**.

### 19.3. Late-arriving events

~~~text
Leaver effectiveAt = 18:00
HRIS event ingestedAt = 18:12
IdP disabled at = 18:13
ERP last successful privileged action = 18:07
~~~

A proper workflow does not merely block from 18:13 onward. It records the **late-effective event**, inspects the 18:00–18:13 window, analyzes post-`effectiveAt` activity as needed, and opens an exception/incident per risk level.

### 19.4. Permissions across multiple relationships

If a person still holds a valid relationship with legal entity B, grants derived from B may continue per policy. However, an identity-wide security compromise may require broader revocation. Events must express **scope and basis**, avoiding global Booleans when multiple relationships exist.

### 19.5. Restoring access must not replay old events

A rehire months later requires a **new relationship/approval**, never replaying `AccountEnabled` from an old snapshot to restore all pre-Leaver rights and sessions.

## 20. Authentication events: login, MFA, and OIDC/SAML

IdPs, authenticators, and relying parties can emit multiple events for a single sign-in.

| Event | Useful data examples | Interpretation risk |
| --- | --- | --- |
| **LoginAttempted** | issuer, asserted identifier, client, time | Real identity not yet known |
| **AuthenticationSucceeded** | issuer+subject, method, auth time, client | Does not prove authorization for all actions |
| **AuthenticationFailed** | result code, asserted ID, device/network context | May be user typo, not automatically an attacker |
| **MFAChallengeIssued** | method, safe challenge ID | Not MFA completion |
| **MFAChallengeCompleted** | factor class, outcome | Must correlate to the right login/session |
| **CredentialResetRequested** | actor, verified recovery path | New credential not yet set |
| **CredentialResetCompleted** | account, method class, policy version | May require revoking old sessions |
| **AccountLocked** | reason, source, effectiveAt | Could be brute force or admin |
| **RiskSignalDetected** | device anomaly, impossible travel signal | A signal, not conclusive proof |

### 20.1. Never log passwords or OTPs

Identity logging must **strip raw passwords, passkey material, OTPs, TOTP seeds, recovery codes, session cookies, access/refresh tokens, and private keys**. Log method types and outcomes, never secret values.

### 20.2. OIDC claims and event logging

In OIDC:

- `iss` and `sub` can link identities within a trust domain.
- `auth_time`, `acr`, and `amr` can help evaluate authentication freshness/assurance per profile.
- `sid` in some flows may relate to sessions, though not present in every token.
- `client_id`, audience, and session references must be mapped accurately.

**An ID token is not an audit event**; do not copy entire JWTs into logs. Nor is it an access token for APIs to evaluate resource permissions.

### 20.3. SAML authentication events

An IdP may log an assertion issued to an SP; the SP may log local session created/ended. Distinguish **SAML assertion issued**, **SP session established**, and **application authorization result**; an issued assertion does not prove the user executed actions successfully.

### 20.4. Login success is not authorization success

A user successfully signing in via SSO and getting denied by `role.grant` at a resource PEP is completely normal. Audits should record two separate events/scopes: **authentication** and **authorization**.

## 21. Session and token-related identity events

One identity may hold IdP sessions, application sessions, OAuth grants, refresh families, PAM sessions, or separate API tokens.

### 21.1. Events to distinguish

- `session.created` – session started.
- `session.reauthenticated` – reauthentication/step-up performed.
- `session.logout.requested` – user/app requested logout.
- `session.revocation.requested` – security/IAM requested invalidation.
- `session.revocation.applied` – session store/issuer confirmed.
- `access.token.issued` – access token issued (do not log raw token).
- `refresh.grant.revoked` – refresh grant/family blocked.
- `effective.access.denied` – PEP verified rejection of access usage.
- `session.expired` – idle/absolute timeout reached.
- `token.reuse.detected` – refresh token replay signal if supported.

### 21.2. RFC 7009 and RFC 7662 do not solve all sessions

**OAuth 2.0 Token Revocation (RFC 7009)** describes requesting token revocation at an authorization server. **OAuth 2.0 Token Introspection (RFC 7662)** describes checking active status/metadata of a token.

An issuer may report a refresh token revoked while **an old JWT access token** continues to be accepted by resource servers until `exp` without online checks or a denylist. A `refresh.grant.revoked` event **does not automatically mean** `access.effectively.denied`.

### 21.3. Session IDs can be credentials

Bearer session cookies/IDs must be treated as **secrets**. Use event correlation references or safely designed HMAC/token fingerprints instead of logging raw session IDs.

### 21.4. Sign-out-all requires a capability matrix

Many SaaS and native apps maintain local sessions not immediately halted by IdP logout. Outcome events should specify **which targets are `VERIFIED_DENIED` and which are `PENDING`/`UNKNOWN`/`NOT_SUPPORTED`**, rather than an overly broad, unverified `AllSessionsRevoked` event.

## 22. Authorization events: RBAC, ABAC, PBAC, and policy decisions

**Authentication** answers "who is the caller?". **Authorization** answers "may the caller perform this action on which resource in the current context?".

### 22.1. Sample authorization event

~~~json
{
  "eventId": "authz-evt-671",
  "eventType": "authorization.decision",
  "schemaVersion": 1,
  "sourceSystem": "finance-api-pep",
  "tenantId": "tenant-a",
  "subject": {
    "identityId": "person-1042",
    "relationshipId": "employment-A-1042"
  },
  "actor": {
    "principalId": "finance-portal",
    "principalType": "APPLICATION"
  },
  "action": "invoice.approve",
  "resourceRef": "invoice-992",
  "decision": "DENY",
  "reasonCode": "SOD_CONFLICT",
  "policyVersion": "finance-authz-v8",
  "occurredAt": "2026-12-10T12:05:00+07:00",
  "correlationId": "req-19388"
}
~~~

This is an illustrative model. Some requests are app-only with no human subject; others use separate delegated subjects and workload actors.

### 22.2. PEP and PDP

- **PDP (Policy Decision Point)** evaluates policies, risks, roles, attributes, and resource state.
- **PEP (Policy Enforcement Point)** enforces PERMIT/DENY at APIs/gateways/applications.
- **PIP (Policy Information Point)** supplies attributes such as HRIS status, department, resource classification, and tenant.

A `PDP_DECISION=DENY` event does not prove the API blocked the call if the PEP bypassed policy. **Enforcement outcomes** at the resource are required.

### 22.3. Policy version must be retained

When a user is denied at 10:00 yet allowed at 10:10, auditors must know **which policy and attributes applied at each point**. Never re-evaluate old events against current policies and draw false conclusions.

### 22.4. Least privilege in logs

Do not write entire invoice records or PII into every authz event. Use **resourceRef, classification, action, reasonCode, and minimal claims**; detailed data is accessed only in protected stores during authorized investigations.

## 23. Access request, approval, and SoD events

Access typically starts with a request, goes through approval, and reaches target provisioning.

### 23.1. Sequence to distinguish

~~~text
AccessRequested
  -> ManagerApprovalRecorded
  -> ResourceOwnerApprovalRecorded
  -> SoDPolicyEvaluated
  -> AccessApproved
  -> EntitlementProvisionRequested
  -> EntitlementAppliedAtTarget
  -> EntitlementVerified
~~~

A workflow may not require every step; policy depends on resource risk. However, **approval must not be mistaken for a confirmed target grant**.

### 23.2. Decision evidence

An approval event needs:

- **Who directly decided** (actor).
- **Who benefits from the access** (beneficiary).
- **Action/resource/tenant/expiry** approved.
- **Reviewer authority** at the time of decision.
- **Policy and SoD result**.
- **Justification, timestamp, workflow version**.
- **Approval ID/decision ID** as correlation key.

If a reviewer was substituted or delegated, record **original reviewer, substitute/delegate, reason, and assignment version** when policy requires. Never attribute the decision to the old reviewer if someone else acted.

### 23.3. Events preventing approval shopping

If access was denied, requesters must not reset history by changing reviewers and obtaining an `AccessApproved` without an appeal trail. Denials, reassignments, and appeals must be retained to detect control circumvention.

### 23.4. SoD violations are independent events

An SoD conflict can be detected when **requesting access**, when **changing roles**, or when **reconciliation** inspects actual permissions. Classify the stage and handle each differently.

## 24. SCIM, provisioning, and events at target applications

**SCIM** is a protocol for managing identities/resources through APIs such as Users/Groups (e.g., RFC 7643/7644). **SCIM API responses do not themselves define a universal event bus**; event-driven monitoring requires logs, webhooks, connector outcomes, or API readbacks depending on the product.

### 24.1. Distinguishing milestones

| Record | Exact meaning |
| --- | --- |
| **ProvisionRequested** | IGA requested provisioning |
| **SCIMRequestSent** | Connector sent HTTP request |
| **SCIMResponseSucceeded** | Target returned a success response per API contract |
| **ProvisioningObserved** | Readback observed account/role |
| **EffectivePermissionVerified** | PEP/resource behaved per policy |
| **ReconciliationDriftDetected** | Desired differs from observed/effective |
| **DeprovisionRequested** | Account/access needs removal |
| **DeprovisionApplied** | Target confirmed change |
| **ResidualAccessDetected** | Effective access persists after revocation |

### 24.2. SaaS residual access scenario

~~~text
18:00 Leaver event
18:01 SCIM PATCH active=false returned success
18:02 SaaS account active=false on management API
18:03 Existing SaaS browser session still permits read data
18:04 Reconciliation identifies RESIDUAL_SESSION
~~~

Do not emit `AllAccessRemoved` just because the SCIM management record shows inactive.

### 24.3. Retries and idempotency

A connector retrying `POST /Users` after a timeout can create duplicates without a matching/idempotent strategy. Enforce **externalId/target ID mapping, create-vs-update semantics, authoritative matching**, and never assume an HTTP retry success means a new account was safely created without readback.

### 24.4. Provisioning failures are also useful identity events

`HTTP 429`, `403`, schema conflicts, stale ETags, unavailable targets, or wrong tenants must log **error code, retry class, target, correlation, and remediation owner**, without logging raw bearer tokens or full sensitive payloads.

## 25. Access recertification and orphan-access events

An **access recertification** campaign generates events for each decision on existing entitlements.

### 25.1. Example sequence

~~~text
CampaignStarted
  -> ReviewItemAssigned
  -> ReviewerReassigned (if owner/Mover changed)
  -> ReviewDecisionRecorded: KEEP / REVOKE / ESCALATE
  -> RemediationRequested
  -> EntitlementRemovedAtTarget
  -> RemovalVerified
~~~

### 25.2. `REVOKE` decision is not an "access removed" event

`ReviewDecisionRecorded=REVOKE` is a governance decision. If SCIM fails to remove the role, `ResidualEntitlementObserved` is evidence of **residual risk** requiring follow-up.

### 25.3. Orphan access

`OrphanAccountDetected` can be emitted when:

- A SaaS account does not map to a valid identity/relationship.
- A service principal lacks an owner/workload.
- A bot was decommissioned yet its ERP account remains `ACTIVE`.
- An admin role lacks a valid approval/provenance.

Do not blindly delete every orphan account immediately if production disruption is a risk; **triage risk, owner, dependencies, and remediation**. Equally, do not default to `KEEP` indefinitely.

### 25.4. Certification evidence

A recertification event must preserve **reviewer actor, authority source, item/entitlement, decision, reason, deadline, assignment version, policy, and remediation outcome**. Never overwrite history when reassigning reviewers.

## 26. PAM/JIT, emergency access, and privileged identity events

Privileged access requires strict auditing due to high impact.

| Event | Meaning | Post-check |
| --- | --- | --- |
| **ElevationRequested** | User/workload requests higher rights | Authority, scope, risk |
| **ElevationApproved** | Reviewer permits a bounded window | Not yet active at target |
| **ElevationActivated** | PAM/target grants privilege | Duration, role, session |
| **PrivilegedSessionStarted** | Shell/console/DB session opened | Actor, target, session ref |
| **PrivilegedActionPerformed** | Action modifying config/roles | Target audit and commit |
| **ElevationExpired** | TTL ended | Any active sessions still open? |
| **SessionTerminated** | PAM/target closes session | Verify process/tunnel |
| **BreakGlassCredentialReleased** | Emergency credential checked out | Custodian and incident ref |
| **EmergencyAccessUsed** | Recovery account logged in | Native logs and purpose |
| **EmergencyAccessReviewed** | Post-emergency review | Rotation and residual grants |

### 26.1. One PAM audit event is insufficient

PAM records the session, yet the account might create **a new API key or admin role** outside the session. After emergency access, emit and reconcile **privilege changes, token issuance, session closure, and new credentials**.

### 26.2. Break-glass identities must not be excluded from logging

For emergency accounts to recover access during an IdP outage, some security controls need fallbacks; however, **native audits, credential custody journals, and post-incident evidence** must still be protected and synchronized upon recovery.

### 26.3. Prevent sensitive data exposure

Never attach privileged session videos or full command output containing secrets onto a normal message bus; pass **access-controlled evidence references**.

## 27. Non-human identities: service accounts, robots, and workloads

**Service-to-service identities** include OAuth clients, cloud managed identities, certificates, SPIFFE IDs, or Kubernetes ServiceAccounts. **Robots/RPA** may use bot accounts to log into UIs/APIs. Both have lifecycles distinct from humans.

### 27.1. Key events

- `workload.registered`, `workload.owner.assigned`.
- `service.principal.created`, `service.principal.disabled`.
- `client.credential.issued`, `client.credential.rotated`, `client.credential.revoked`.
- `certificate.renewed`, `certificate.expired`, `trust.bundle.changed`.
- `federation.trust.changed`, `cloud.role.assigned`.
- `robot.job.started`, `robot.business.action.completed`, `robot.job.failed`.
- `workload.decommission.requested`, `workload.identity.removed.verified`.
- `service.owner.leaver.detected`, `orphan.workload.detected`.

### 27.2. Actor and owner differ

An API event has **actor=workload:orders-prod**, while **technicalOwner=platform-team** and **resourceOwner=inventory-team**. Audits must keep them distinct; never attribute a robot's API requests to the developer who created the bot.

### 27.3. Owner Mover/Leaver does not mean the workload auto-retires

When an owner departs, revoke **the former owner's administrative privileges**, hand over ownership, and inspect credentials they could access; valid workloads can keep running. When **the workload itself retires**, remove clients/trusts/roles and verify no access remains.

### 27.4. Token issuance and still-valid access

Rotating a client secret blocks new issuance, yet **already-issued access tokens** may still work until expiry or until PEPs enforce deny state. A `client.credential.rotated` event does not itself prove old tokens are invalidated.

### 27.5. Auditing robots by job/run

A robot account can process thousands of transactions. Attach **robotId, principalId, jobId/runId, artifact revision, target transaction, tenant, action, and outcome**. `runId` aids correlation without replacing **authenticated principal**.

## 28. CloudEvents, Security Event Tokens, and interoperability

When integrating many systems, organizations can adopt **existing envelope standards** rather than inventing everything from scratch.

### 28.1. CloudEvents

**CloudEvents** defines a common set of envelope attributes such as `specversion`, `id`, `source`, `type`, and optionally `subject`, `time`, `datacontenttype`, and `data`.

**Illustrative** example (containing no real identifiers or data):

~~~json
{
  "specversion": "1.0",
  "id": "evt-hris-1881",
  "source": "/hris/employment",
  "type": "com.example.identity.relationship.ended.v2",
  "subject": "employment-A-1042",
  "time": "2027-03-31T18:00:00Z",
  "datacontenttype": "application/json",
  "data": {
    "identityId": "person-1042",
    "relationshipId": "employment-A-1042",
    "tenantId": "tenant-a",
    "effectiveAt": "2027-03-31T18:00:00Z",
    "aggregateVersion": 18
  }
}
~~~

This is an illustrative CloudEvents-style message: **CloudEvents is an envelope; it does not standardize the IAM business semantics of the payload**. `source` and `type` do not prove authority; producer authentication and policy checks are required.

### 28.2. Security Event Tokens and shared signals

Systems using **Security Event Tokens (SET)**, **Shared Signals Framework, CAEP, and RISC** can exchange security/access state change signals depending on implementation and profile.

Do not assume every product supports the same signal types, schemas, processing times, or revocation semantics. When using them, verify **sender trust, event types, subject identifiers, claims, receiver behavior, and data-plane enforcement**.

### 28.3. Do not pick a standard solely for popularity

An organization might use CloudEvents for internal workflows and native IdP logs for SIEM, normalizing via adapters. What is essential is **accurate semantic contracts and mappings**, not renaming every payload to one format.

### 28.4. Translating vendor-specific events

One vendor logs `user_suspended`, another `account_disabled`. Canonical mappers must establish:

- Is the account **blocked from new logins**?
- Do old groups/roles remain?
- Were sessions/tokens revoked?
- Does the event describe a **request** or **observed state**?
- Is the timestamp effective or processed?
- Are target and tenant accurate?

If unclear, classify as `UNKNOWN` and require capability validation rather than collapsing into `AccessRevoked`.

## 29. Securing the event pipeline: authentication, authorization, and anti-spoofing

Identity events often trigger **provisioning, deprovisioning, or account blocking**. If an attacker forges events, consequences can include **privilege escalation or widespread denial of service**.

### 29.1. Risk-based mandatory controls

| Risk | Example | Control |
| --- | --- | --- |
| **Forged event** | Attacker emits `AccessApproved` | Producer mTLS/token/signature, authorization |
| **Replayed event** | Resending old grant event | Dedup, version, state guard |
| **Out-of-order event** | Old Joiner arrives after Leaver | Monotonic state/version |
| **Cross-tenant spoof** | Event from `tenant-a` affects `tenant-b` | Tenant scoping from trusted registry |
| **Schema injection** | New field alters entitlement semantics | Schema versioning/validation |
| **Log injection** | Username contains newlines forging audit records | Structured logs/escaping |
| **Queue tampering** | Consumer routed to wrong topic/role | Broker ACLs, encryption, topic controls |
| **Poison message** | Malformed payload causes infinite retries | Dead-letter, quarantine, backoff |
| **Privilege escalation by consumer** | Consumer holds org-wide admin scope | Least privilege for service identities |
| **Audit deletion** | Attacker deletes events after granting access | Tamper-evident storage, access separation |
| **PII leakage** | Payroll/ID docs enter logs | Redaction, data classification |
| **Availability attack** | Flood of Leaver events | Rate limits, authority guards, incident response |

### 29.2. Never trust self-declared actor fields in requests

JSON containing `actorRole=HR_ADMIN` does not prove the caller is an HR admin. Use **authenticated producer identity**, a trusted source registry, and authorization on **event type/action/tenant**.

### 29.3. Broker ACLs are part of IAM

Authorize:

- Which producers can **publish** to which topics?
- Which consumers can **subscribe** to sensitive events?
- Who can **replay** or reset consumer offsets?
- Who can **delete/alter retention policies**?
- Who can view payloads containing employee status, failure reasons, or privilege details?

These are privileged rights that could lead to identity leaks or unauthorized workflow triggers.

### 29.4. Protecting against event-driven denial of service

A forged bulk Leaver event could cause the system to disable thousands of users. High-risk actions need **source authority, anomaly thresholds, bulk action controls, and manual escalation modes** when necessary, never blindly trusting every event arriving on the bus.

## 30. Privacy, data minimization, and secret hygiene

Identity events contain sensitive data: employment status, roles, authentication failures, location/device signals, network addresses, and sometimes security incident details.

### 30.1. Purpose-driven design

An event used to **block roles upon Leaver** typically needs only **identityRef, relationshipId, effectiveAt, event type, source, and policy**. It rarely needs personal reasons for departure.

An event used to **analyze failed-login patterns** may need timestamps, clients, reason codes, sensitivity-reduced network/device context, and subject match confidence. Never collapse this into an unbounded surveillance profile.

### 30.2. Fields to exclude from general streams/logs

- Passwords, OTPs, TOTP seeds, MFA recovery codes, passkey private material.
- Raw access/refresh tokens, still-usable signed client assertions, session cookies.
- Identity documents, biometric templates, verification photos.
- Vault secrets, cloud keys, private certificates.
- Full HR records/medical/disciplinary details unnecessary for IAM.
- Full business object payloads when a resource reference suffices.
- Unmasked PII disproportionate to purpose/authorization.

### 30.3. Reference strategy

~~~json
{
  "eventType": "identity.proofing.completed",
  "subjectRef": "person-1042",
  "result": "VERIFIED",
  "assuranceRef": "policy-level-2",
  "evidenceRef": "protected-evidence-550",
  "policyVersion": "proofing-v4"
}
~~~

`evidenceRef` is solely a **reference**; accessing the actual evidence requires separate authorization, auditing, and retention.

### 30.4. Retention by event category

Classify as:

- **Operational retry events:** short retention per requirements.
- **Authentication/security logs:** retained for detection/investigation.
- **Approval/provisioning/audit evidence:** retained per contract/audit policy.
- **Sensitive proofing evidence:** separately protected and deleted per policy.
- **Aggregate metrics:** may be kept longer once unnecessary personal data is removed.

There is no universal retention period for all countries or data types. Enforce **valid policies, legal holds where applicable, data minimization, and data handling rights**.

### 30.5. Pseudonymization is not full anonymization

A pseudonymized `identityId` can still link back to a person via a registry; access controls and sharing limits must still apply. Never treat replacing an email with `person-1042` as eliminating all privacy obligations.

## 31. Identity event integrity and audit evidence

Events regarding provisioning, policy edits, MFA resets, and Leavers carry **evidentiary value**. A privileged attacker may try to **delete/modify logs**, alter ordering, forge outcomes, or disable logging while acting.

### 31.1. Layers of protection

- **Transport integrity:** mTLS/TLS channels or appropriate signing mechanisms for producers/brokers.
- **Authentication/authorization:** verify producer identity, restrict publish/subscribe/replay by topic, tenant, and event type.
- **Append-only/tamper-evident:** restrict modification/deletion, optionally using digests, hash chains, or signatures per threat model.
- **Immutable/retention controls:** evidence stores protected against out-of-process deletion/modification, with policy lifecycles.
- **Cross-source correlation:** compare HRIS/IGA events with IdP/SaaS/PEP to spot gaps.
- **Logging pipeline monitoring:** alert on stopped streams, abnormal volume drops, consumer offset rollbacks, or audit export failures.
- **Role separation:** someone able to grant admin roles must not implicitly hold permission to delete audits of that action.
- **Incident evidence management:** govern access, provenance, legal holds, and chain of custody when needed.

### 31.2. Hashes do not prove events were logged completely

A hash chain helps detect **whether stored records were altered**, but does not prove every real action was recorded initially. If a producer omits an event, the chain can still verify cleanly.

Add **completeness checks**: sequence gaps, source heartbeats, outbox backlogs, target activity readbacks, count reconciliations, and pipeline monitoring.

### 31.3. Securing source and time

If an event is signed by a compromised system, the signature may be valid while content is malicious. Source trust requires **producer hardening, authority checks, role separation, key rotation, and independent reconciliation**.

### 31.4. Immutable auditing does not mean perpetual data

Combine integrity with **retention, data protection, access restriction, and policy-driven deletion**. Never use "append-only" as an excuse to retain PII or secrets indefinitely.

## 32. Identity events in SIEM and risk detection

A single event rarely suffices to conclude compromise. **SIEM/detection rules** correlate across identity, client, time, device, resource, tenant, and actor.

### 32.1. Sequences to monitor

| Event sequence | Indicator | Verification action |
| --- | --- | --- |
| **MFA reset → new factor → privileged role** | Possible account takeover | Verify recovery/approval, actor, and device |
| **Failed login burst → success → data export** | Credential attack / anomaly | Check IP/device, risk, business context |
| **Leaver effective → API PERMIT** | Residual access after offboarding | Revoke session/role, review target outcome |
| **Mover → old role still used** | Stale entitlement/JWT claim | Check PEP, target role, and expiry |
| **Service owner Leaver → new client secret** | Former staff/automation invalid | Check actor, vault, CI/CD, and approval |
| **Break-glass login outside incident** | Emergency privilege abuse | Security escalation and native audit |
| **Role granted → audit disabled** | Potential privilege concealment | Review change control and log integrity |
| **Privilege elevation → policy change → new token** | Privileged persistence risk | SoD, actor, and credential audit |
| **Unmanaged user → SCIM disable failed** | Deprovision drift | Retry, block effective access |
| **Robot run outside schedule → export** | Automation misuse | Check artifact/run ownership |
| **Refresh-token reuse detected** | Token theft or client concurrency | Validate signal and issuer behavior |
| **Identity linking changed → account permissions expanded** | Merge/mapping risk | Manual review of identity graph |

### 32.2. Guarding against false positives

- Traveling employees may sign in from unfamiliar networks.
- A system may retry MFA multiple times due to device glitches.
- Slow SCIM sync may create transient drift within policy limits.
- A bot may be permitted to run after hours and export scheduled reports legitimately.

Detection rules require **risk context, allowlisted maintenance windows, source confidence, business approvals, and response owners**; never auto-lock thousands of identities on an ambiguous condition.

### 32.3. "No events" can be a signal

If an IdP normally emits thousands of auth events and the stream suddenly stops, it could be a **logging outage or pipeline attack**. Maintain heartbeat/volume anomaly alerts and check source systems rather than treating "no alerts" as safe.

### 32.4. Detection does not perform remediation

A `ResidualAccessDetected` alert needs a workflow with **owner, target, policy, severity, SLA, triage, action, and verification**, not just a dashboard entry.

## 33. Correlation, causality, and event-driven troubleshooting

When access drift is detected, operators need to **trace from cause to effect** via correlation IDs, while distinguishing true causality from mere temporal proximity.

### 33.1. Sample trace chain

~~~text
HRIS evt-1001: Mover effective
    correlationId = jml-1042-v17
    aggregateVersion = 17

IGA evt-1002: Desired roles recalculated
    causationId = evt-1001
    removed = CRM.SalesAdmin

SCIM evt-1003: Deprovision request sent
    causationId = evt-1002
    target = crm-saas

SCIM evt-1004: Target returned 429
    causationId = evt-1003
    retry = scheduled

Audit evt-1005: CRM role still observed
    correlationId = jml-1042-v17
    result = RESIDUAL_ACCESS
~~~

### 33.2. Correlation ID does not replace original events

`correlationId` may describe only the overarching workflow. To prove which event triggered which command, use **causation IDs and target operation IDs**; to prove target account/role state, use **source/target evidence**.

### 33.3. Tracing across async boundaries

An initial request creates an outbox entry; a worker processes it minutes later and the SCIM target returns 429. The original HTTP `traceId` may no longer apply; consumers should start a new trace while carrying **business correlation and causation references** so investigations stay unbroken.

### 33.4. Do not reconstruct historical state from current snapshots

An audit of last month's grant must use the **policy, owner, manager, and entitlement provenance as of grant time**, not simply the current registry where relationships may have changed.

## 34. Reconciliation: connecting identity events to actual state

**Reconciliation** bridges **intended/executed events** and **actual rights**.

### 34.1. Three layers to reconcile

~~~text
DESIRED STATE:
  Policy/JML says entitlement SalesAdmin must be removed.

OBSERVED STATE:
  SaaS account still holds group SalesAdmin.

EFFECTIVE ACCESS:
  SaaS API with issued session still PERMITS approve discount.

Identity event lineage:
  HRIS Mover -> IGA revoke command -> SCIM retry failed
  -> target readback EXTRA_ROLE -> PEP verification
~~~

### 34.2. Classification matrix

| Desired | Observed/effective | Event to emit | Action |
| --- | --- | --- | --- |
| User Leaver, no access | SaaS account ACTIVE | `residual.account.detected` | Disable, revoke, incident if needed |
| Old role removed | Group still exists | `entitlement.drift.extra` | Remove role, check source |
| Approved grant | Target lacks role | `entitlement.drift.missing` | Retry after confirming approval |
| Session revoked | Old JWT still PERMITS | `session.revocation.ineffective` | PEP/denylist/token strategy |
| Workload retired | OAuth client still mints tokens | `workload.orphan.detected` | Revoke client/trust |
| Manager Mover | Owner registry still points to old person | `reviewer.authority.stale` | Reassign review |
| Target unresponsive | Unknown if rights exist | `identity.state.unknown` | Exception and retry readback |
| Account status inactive | Access denied and roles removed | `deprovision.verified` | Close per policy |

### 34.3. Reconciliation events are measurement facts

An `entitlement.drift.extra` event needs **observedAt, evidence source, snapshot version, target, tenant, identity mapping confidence, and current desired baseline**. If a connector fails to read the target, `UNKNOWN` differs from `NO_RIGHTS`.

### 34.4. Do not re-provision from stale snapshots

Access validly revoked due to Leaver must never be recreated because an old Joiner event or saved recertification snapshot was replayed. Consumers must check **current authoritative lifecycle state** before applying grants.

## 35. Java/Spring: event envelope models and validation

Identity events can be modeled as **immutable records** in Java, using DTOs for deserialization and separating validation and policy logic.

### 35.1. Illustrative Java model

~~~java
// Modern Java illustrative model; not a standalone buildable system.
record IdentityRef(
        String identityId,
        String relationshipId,
        String tenantId) {}

record IdentityEvent<T>(
        String eventId,
        String eventType,
        int schemaVersion,
        String sourceSystem,
        String sourceEventId,
        IdentityRef subject,
        String actorPrincipalId,
        Instant occurredAt,
        Instant effectiveAt,
        long aggregateVersion,
        String correlationId,
        String causationId,
        T payload) {}

record RelationshipEndedPayload(
        String newStatus,
        String reasonCode) {}
~~~

### 35.2. What the type system does not guarantee automatically

A valid Java record can still contain:

- `sourceSystem="hris"`, yet the request came from an unauthorized caller.
- An `identityId` belonging to another tenant.
- `aggregateVersion=-5` or a duplicate event ID.
- `effectiveAt` violating policy.
- A forged `AccessApproved` event without an approval artifact.
- A self-declared `actorPrincipalId`.

Require **schema validation, authenticated producer, authorization, identity mapping, stateful policy checks, and auditing** prior to processing.

### 35.3. Minimum validation order

~~~text
1. Authenticate event transport/sender.
2. Validate event signature or trusted delivery channel.
3. Validate schema and supported version/type.
4. Check producer may publish this event type/tenant.
5. Resolve subject via authoritative source; check mapping.
6. Dedup event ID and compare aggregate version.
7. Evaluate effectiveAt/current policy and target scope.
8. Persist event and resulting commands atomically if possible.
9. Dispatch side effects with idempotency.
10. Read back target state, record verification.
~~~

## 36. Java/Spring: transactional outbox and idempotent consumers

### 36.1. Illustrative producer service

~~~java
// PSEUDOCODE: repositories, services, and types are conceptual models.
@Service
class IdentityLifecycleService {

    private final IdentityRepository identities;
    private final IdentityEventOutbox outbox;

    @Transactional
    public void applyAuthoritativeMover(
            VerifiedHrisEvent event) {

        IdentityRecord current =
            identities.lockByRelationship(event.relationshipId());

        if (event.aggregateVersion() <= current.sourceVersion()) {
            return; // duplicate/stale; record diagnostics elsewhere
        }

        if (!current.matchesTenant(event.tenantId())) {
            throw new IdentityMappingConflict();
        }

        current.applyVerifiedRelationshipChange(event);
        identities.save(current);

        outbox.append(
            IdentityEventFactory.moverApplied(event, current)
        );
    }
}
~~~

**Principle:** a local transaction persists **identity state + outbox record**, without treating the event as already delivered to SaaS or roles as changed.

### 36.2. Consumer pseudocode with dedup and target commands

~~~java
// PSEUDOCODE: simplifies transaction/locking/exception strategies.
@Service
class IdentityEventHandler {

    private final ProcessedEventRepository processed;
    private final IdentityRegistry registry;
    private final PolicyEngine policy;
    private final CommandOutbox commands;

    @Transactional
    public void onEvent(VerifiedIdentityEvent event) {

        if (processed.alreadySeen(
                event.sourceSystem(), event.eventId())) {
            return;
        }

        IdentityState state = registry.current(
            event.identityId(), event.relationshipId());

        if (event.aggregateVersion() < state.sourceVersion()) {
            processed.markIgnoredStale(event);
            return;
        }

        PolicyDecision decision =
            policy.calculateDesiredChange(state, event);

        commands.appendAuthorizedActions(
            event.eventId(),
            decision.targetOperations()
        );

        processed.markAccepted(event);
    }
}
~~~

**Not production-ready code.** Real implementations must handle:

- Race between `alreadySeen` and `markAccepted`: **unique constraints/transactions**.
- Equal version with differing events: conflict handling, never silently merging.
- Atomicity across result state, processed markers, and outbox.
- Target connector authorization on **resource/tenant/action**.
- Missing intermediate events: snapshot refresh/quarantine, never applying access from uncertain data.
- Retries/backoff, dead-lettering, and transient vs. permanent failures.
- Protecting audit trails when ignoring stale events.
- `Leaver` state guard so an old async Joiner command cannot re-provision.

### 36.3. Avoid uncontrolled side effects inside DB transactions

An HTTP SCIM request executed inside a DB transaction might succeed at SaaS before the DB rolls back; retries then cause access drift. **Command outboxes** decouple internal commits from external side effects and support reconciliation.

### 36.4. Consumers can be split into two categories

- **Operational consumers:** authorized to orchestrate accounts/roles per policy, requiring current-state checks and idempotency.
- **Analytics/audit consumers:** only read/store/analyze events, never authorized to re-grant access on replay.

Separating these two prevents log analysts from accidentally holding production provisioning/revocation capabilities.

## 37. SQL: checking duplicates, lag, and entitlement drift

Assume a data warehouse holds a **normalized, timezone-explicit, PII-minimized** table:

~~~sql
-- Illustrative schema, not production DDL.
-- identity_event_log(
--   event_id, source_system, event_type,
--   subject_identity_id, relationship_id, tenant_id,
--   occurred_at, effective_at, ingested_at,
--   aggregate_version, correlation_id, outcome
-- )
~~~

### 37.1. Detecting duplicate event IDs within the same source

~~~sql
SELECT
    source_system,
    event_id,
    COUNT(*) AS occurrences
FROM identity_event_log
GROUP BY source_system, event_id
HAVING COUNT(*) > 1;
~~~

**Duplicates at ingestion** are not necessarily business bugs; brokers may be at-least-once. What must be verified is that consumers did not cause **duplicate side effects**.

### 37.2. Finding late-received Leaver events

~~~sql
SELECT
    event_id,
    subject_identity_id,
    relationship_id,
    effective_at,
    ingested_at,
    (ingested_at - effective_at) AS effective_to_ingest_lag
FROM identity_event_log
WHERE event_type = 'identity.relationship.ended'
  AND ingested_at > effective_at
ORDER BY effective_to_ingest_lag DESC;
~~~

The timestamp subtraction above uses **PostgreSQL-style SQL** and may need adjustment per warehouse. Never use this lag as sole proof of risk: events may be entered per policy, or source timestamps may have varying precision.

### 37.3. Detecting observed accounts lacking desired entitlements

~~~sql
SELECT
    o.identity_id,
    o.tenant_id,
    o.target_account_id,
    o.entitlement_id
FROM observed_entitlement AS o
LEFT JOIN desired_entitlement AS d
    ON d.identity_id = o.identity_id
   AND d.tenant_id = o.tenant_id
   AND d.target_account_id = o.target_account_id
   AND d.entitlement_id = o.entitlement_id
WHERE d.identity_id IS NULL;
~~~

This is an **illustrative query** for excess rights. Real systems must normalize **snapshot times, group-derived permissions, role expansion, deny policies, lifecycle `effectiveAt`, multi-relationship scopes, and identity linking confidence**.

### 37.4. Never use analytics SQL as provisioning authority

A log table may lag or contain unverified records. Provisioning/revocation systems must rely on **authoritative identity registries, approvals, and current policy**, never granting roles just because a data warehouse shows a row.

## 38. Case study A: Late Leaver event and unrevoked SaaS access

### 38.1. Context

A contractor uses IdP SSO, SaaS ERP, and VPN. HRIS terminates the contract at 18:00, but a webhook outage delays event arrival at IGA until 18:12.

### 38.2. Event timeline

~~~text
18:00  HRIS relationship ended (effectiveAt)
18:03  ERP local session performs invoice.read
18:07  VPN connection still active
18:12  HRIS event ingested by IAM
18:13  IGA security block + revoke commands
18:14  IdP denies new sign-in
18:15  SCIM marks ERP user inactive
18:16  ERP browser session still permits read
18:17  Reconciliation emits RESIDUAL_SESSION
18:20  SaaS session terminated via supported method
18:21  Effective denial verified
~~~

### 38.3. Analysis

- `Leaver` is **business-effective at 18:00**, not 18:12.
- IdP disable did not immediately terminate the local ERP session.
- `SCIM active=false` did not prove zero effective access.
- Investigation must review 18:00–18:21 activity per risk level.
- `RESIDUAL_SESSION` needs an owner/remediation and evidence, never cleared from dashboards upon SCIM 200.

### 38.4. Lesson

**Identity events link business time, executed commands, and actual permission state.** Without separating these layers, offboarding can be falsely reported as complete.

## 39. Case study B: Mover, out-of-order events, and residual admin rights

### 39.1. Context

An employee transfers Sales → Finance. HRIS emits Mover version 10 followed by Leaver version 11 when the contract ends right afterward. The broker delivers v11 before v10.

### 39.2. Incorrect behavior

~~~text
Consumer handles v11:
  disable account + revoke SalesAdmin

Consumer later handles v10:
  add FinanceReader + enable account

Result:
  Leaver becomes ACTIVE again.
~~~

### 39.3. Correct design

- **Aggregate version/current authoritative state** shows v10 is stale once v11 is applied.
- Consumers never re-enable identities from old Mover events.
- Target commands carry identity relationship/version guards.
- IGA reconciles against current HRIS state and observed roles.
- Stale events are audited/quarantined as needed, never erasing evidence.
- For genuine rehires, require a **new relationship/effective event** and appropriate approval.

### 39.4. Lesson

**Event ordering and identity lifecycle guards** are security controls, not merely message queue reliability issues.

## 40. Case study C: Service account owner Leaver with active robot

### 40.1. Context

Robot `rpa-invoice-prod` uses an ERP account and a vault secret. Its technical owner transfers departments and later leaves, yet the robot still runs nightly.

### 40.2. Events to link

~~~text
HRIS: owner Mover
IGA: owner responsibility changed
Vault: old owner access removed
Robot Registry: new owner assigned
Security: credential previously exposed? risk review
RPA: approved job continues
ERP: robot role still scoped correctly
Reconciliation: no unauthorized human access or orphan bot
~~~

If the robot retires:

~~~text
RobotRetirementApproved
  -> Scheduler disabled
  -> Credentials revoked
  -> ERP account disabled
  -> Local sessions/token issuance blocked
  -> Target readback verified
  -> Audit archived under retention policy
~~~

### 40.3. Lesson

**Owner JML and non-human identity lifecycles are two distinct event streams.** Owner Leaver does not mean immediately deleting a production bot; neither does it allow the former owner to retain credentials or vault roles.

## 41. Identity event and pipeline test matrix

| Test case | Input conditions | Expected result |
| --- | --- | --- |
| 1. Valid HRIS Joiner | Valid identity/relationship, future `effectiveAt` | No premature production grants |
| 2. Joiner duplicate | Same `sourceEventId` delivered twice | Single state transition/side effect |
| 3. Joiner canceled | Cancel event arrives before start effective | Pending grants blocked |
| 4. Timely Mover | Sales → Finance | Old rights removed, new grants evaluated |
| 5. Late Mover | Event v10 after Leaver v11 | Stale event does not re-enable |
| 6. Missing aggregate version | Incomplete source sequence | Current-state validation/quarantine per policy |
| 7. Same email, different identity | Two subjects share an email | No blind merge |
| 8. Unresolved subject | Uncertain source → identity mapping | `CONFLICT`, no roles granted |
| 9. Cross-tenant event | `tenant-a` producer sends `tenant-b` event | `DENY` |
| 10. Forged producer | Caller lacks authority to emit Leaver | Reject and alert |
| 11. Replayed signed event | Old event replayed | Idempotent/stale guard |
| 12. Invalid schema version | Consumer cannot parse payload | Reject/quarantine, no side effects |
| 13. Event with secret | Password/access token in payload | Schema/privacy validation or redaction |
| 14. Malicious log string | Username has newlines/control chars | Structured logging, no log forging |
| 15. Future HRIS `effectiveAt` | Early termination entry | Change applied at right effective time |
| 16. Late-ingested HRIS event | Leaver effective 12 minutes ago | Revoke and review exposure window |
| 17. Two relationships | One contract ends | Only scoped grants revoked |
| 18. SCIM 200 yet target role remains | Connector response succeeded | Residual state, not `VERIFIED` |
| 19. SaaS local session persists | Account inactive yet session alive | Session exception/revocation |
| 20. PEP permits after revoke | Stale JWT/group claim remains | Residual-access alert |
| 21. Authentication failure | Unverified asserted username | Do not assert actor onto identity |
| 22. OIDC login success | User authenticated | Do not infer all APIs permitted |
| 23. Authorization DENY ignored | PDP denies, target still runs | PEP enforcement gap |
| 24. Reviewer reassignment | Old reviewer loses rights | Audit real actor and version |
| 25. SoD exception | Bot self-requests and self-approves | Block/trace per policy |
| 26. PAM recording gap | Privileged session has actions missing logs | Evidence gap and remediation |
| 27. Break-glass usage | Emergency login without incident | Alert and security review |
| 28. Service owner Leaver | Bot still needed | Revoke human rights, hand over owner |
| 29. Robot retired | ERP account still enabled | Orphan/residual event |
| 30. Outbox crash after commit | DB committed, broker missed | Dispatcher retries with same event ID |
| 31. Broker duplicate | Consumer receives two records | Idempotency and no duplicate provisioning |
| 32. Broker out-of-order | Event v12 before v11 | Monotonic state/refresh |
| 33. Consumer crash after target call | Target applied, ack lost | Safe retry + readback |
| 34. Poison message | Malformed payload loops retries | Quarantine, alert, queue stays healthy |
| 35. SIEM stream silent | Anomalous absence of auth events | Heartbeat/volume alert |
| 36. Missing target readback | Connector returns no data | `UNKNOWN`, never auto-`PASS` |
| 37. Audit tampering | Attempt to delete role grant event | Tamper detection / access separation |
| 38. Source signing key compromised | Event signature still valid | Independent trust/risk response |
| 39. Analytics replay | Re-reading historical events | Does not call SCIM grants |
| 40. Data retention expired | Event with PII past retention | Lifecycle handling per policy and legal hold |
| 41. Concurrent role commands | Revoke and grant to same target | Ordering/current policy guard |
| 42. Wrong effective-time zone | UTC/local mismatch | Timezone and clock handling test |

### 41.1. End-to-end testing

~~~text
Authoritative source emits identity event
  -> Transport/producer authenticated
  -> Schema/semantic/tenant/identity validated
  -> Current version and effectiveAt evaluated
  -> Event stored and outbox/command recorded
  -> Consumer processes idempotently
  -> IdP/SCIM/PAM/target applies authorized change
  -> Target observed state read back
  -> Effective access verified where required
  -> Audit/KPI/exception updated
~~~

A test verifying only that a message appeared on the broker **does not prove IAM provisioned or revoked permissions accurately**.

## 42. KPIs for identity logging and event quality

| KPI | What it measures | Pitfall to avoid |
| --- | --- | --- |
| **Authoritative event coverage** | JML/IdP/SCIM/PAM sources with event mappings | Counting message volume instead of coverage |
| **Event validation failure rate** | Invalid schema/authority/mapping | Do not blame IAM for all rejections |
| **Source-to-ingest latency** | Lag from source to pipeline | Do not confuse `effectiveAt` with `occurredAt` |
| **Effective-to-denial latency** | From Leaver/revoke effective to PEP `DENY` | Do not measure SCIM 200 alone |
| **Event dedup effectiveness** | Duplicates prevented from causing repeated side effects | Do not rely solely on broker dedup |
| **Out-of-order event count** | Events arriving out of aggregate version order | Do not apply stale state |
| **Identity mapping conflict rate** | Subjects lacking certain mapping | Do not force matches via email |
| **Outbox/backlog age** | Unsent or stuck events/commands | Do not hide consumer outages |
| **Dead-letter unresolved age** | Unprocessed malformed messages | Never purge DLQ without cause |
| **Provisioning-to-verified latency** | From approval to target match | Do not count request-sent as complete |
| **Residual entitlement count** | Rights remaining after revoke/Mover/Leaver | Segment by risk and target |
| **Audit evidence completeness** | Actor, source, policy, target, outcome present | Do not log secrets for "completeness" |
| **Event integrity incidents** | Tampering/gaps/unauthorized publishing | Do not rely solely on hashes |
| **Security signal detection delay** | Risk event to alert triage | Monitor false positives |
| **Privileged action coverage** | PAM/cloud/admin changes audited | Session recordings alone are insufficient |
| **Non-human ownership coverage** | Service/robot principals with valid owners | Do not leave the deployer as permanent owner |
| **Reconciliation unknown rate** | Unverifiable targets | `UNKNOWN` differs from `NO_ACCESS` |
| **Privacy policy conformance** | Redaction, retention, access enforcement | Retaining more data does not mean better quality |

Segment metrics by **tenant, risk tier, source, target, identity type, and time**, avoiding good averages that hide an unlogged privileged system.

## 43. Identity event design checklist

| Question | Required evidence |
| --- | --- |
| Do event types accurately reflect facts/requests/outcomes? | Event taxonomy and contracts |
| Is source authority defined per attribute? | Ownership/provenance matrix |
| Are `identityId`/`relationshipId`/tenant scope included? | Canonical schema |
| Are subject, actor, resource, and target separated? | Event DTOs and audit tests |
| Are `eventId`/`sourceEventId` present for dedup? | Producer/consumer contracts |
| Are aggregate versions or current-state guards enforced? | Out-of-order tests |
| Is `effectiveAt` separated from `occurredAt`/`ingestedAt`? | Lifecycle time semantics |
| Are `schemaVersion` and backward-compatibility plans present? | Schema registry/contract tests |
| Are producers authenticated and authorized per event type? | mTLS/tokens/signatures and ACLs |
| Is validation present when source identity is unlinked? | Conflict queue/workflow |
| Is there an outbox or reliable delivery strategy? | State/outbox transaction tests |
| Are consumers idempotent with replay guards? | Retry tests |
| Are dead-lettering and alerts present on consumer failure? | Monitoring and remediation |
| Are command sent, target applied, and verified distinguished? | State machine |
| Are late Leavers and residual access alerted? | Latency/PEP evidence |
| Are active sessions/tokens protected against residual use? | Session/issuer/PEP integration |
| Are IdP login events separated from authz decisions? | Authentication/authorization logs |
| Are SCIM capabilities checked per target? | Connector matrix |
| Are access approval/recertification decisions linked? | Decision correlation refs |
| Do PAM/JIT/break-glass have native evidence? | Privileged auditing |
| Do robot/service account events carry owner/run? | Workload inventory |
| Is owner Mover/Leaver lifecycle supported? | JML delegation and custody tests |
| Are cross-tenant spoofing/replays prevented? | Negative tests |
| Are log forging/injection and audit tampering prevented? | Structured logs, integrity controls |
| Are heartbeats and completeness checks present on silent streams? | Pipeline monitoring |
| Are privacy/data minimization enforced for HR/proofing/MFA? | Redaction, classification |
| Are retention/holds/deletion aligned with policy? | Log governance |
| Are replay/delete/subscribe permissions protected? | Broker/storage ACLs |
| Are desired vs. observed vs. effective access reconciled? | Reconciliation |
| Do failed/UNKNOWN events have owners and SLAs? | Exception tickets |
| Are policy/source versions stored for historical investigation? | Audit lineage |
| Is there a runbook when the event pipeline is unavailable? | Fault-handling exercises |
| Are event replays prevented from re-provisioning? | Analytics-vs-operational separation |

## 44. Common misconceptions

1. **"An identity event is any log line containing a username."** Events require semantic contracts, sources, and subject context.
2. **"Events from HRIS always take effect immediately upon ingestion."** `effectiveAt` and policy are required.
3. **"Email is a person's unique ID."** Emails can change, collide, or be recycled.
4. **"Actor and subject are always the same person."** Workflows, admins, and services act on behalf of or upon others.
5. **"SCIM 200 means the user has lost all rights."** Sessions, tokens, and local roles can remain.
6. **"AccessApproved means the entitlement exists."** Approval differs from execution and verification.
7. **"A REVOKE decision means the role is removed."** Target outcomes and readbacks are required.
8. **"The broker delivers events exactly once so targets do not need idempotency."** End-to-end side effects can still duplicate.
9. **"A later-arriving event is always newer."** Duplicates, replays, and out-of-order delivery occur.
10. **"Timestamps suffice in place of sequences/versions."** Sources experience clock skew and retries.
11. **"Sharing a correlationId proves causality."** Causation and evidence are required.
12. **"CloudEvents standardizes all IAM business semantics."** It defines only a common envelope.
13. **"Signatures guarantee an event cannot hold false data."** Compromised signed producers remain a risk.
14. **"A hash chain in the audit store means all actions were logged."** It does not prove completeness.
15. **"Shipping logs to SIEM achieves secure auditing."** Integrity, retention, authorization, and event quality are needed.
16. **"Complete logging means recording tokens/passwords."** Secrets must not appear in logs.
17. **"An OIDC ID token is an audit record."** Tokens differ from events and pose PII/replay risks.
18. **"Login success means the user can read all data."** AuthN differs from AuthZ.
19. **"A SIEM alert proves the account was compromised."** Alerts require triage and context.
20. **"No suspicious events means no incidents."** Logging gaps can mask incidents.
21. **"Robots have no human user so they need no owner."** Non-human identities require accountability.
22. **"Owner Leaver means all workloads they created must be deleted immediately."** Transfer ownership and assess purpose.
23. **"SCIM manages all client secrets/certificates."** Not by default.
24. **"Invalid events can be silently dropped without logging."** Quarantine and security correlation are needed.
25. **"Replaying old events in analytics is safe for provisioning."** Side-effect consumers must be isolated.
26. **"Every error can retry indefinitely."** Poison messages require DLQ and dedicated handling.
27. **"Target UNKNOWN means no access remains."** `UNKNOWN` must be tracked.
28. **"Just delete logs at expiry; no policy needed."** Retention, holds, and privacy require governance.
29. **"An IdP-disabled account has zero API access."** PEPs may still accept JWTs or local sessions.
30. **"Counting events is an IAM quality KPI."** Measure reliability and effective change enforcement.

## 45. Self-assessment questions

1. What is an identity event? How does it differ from current identity state, commands, and logs?
2. Why does `AccountDisableRequested` not equal `EffectiveAccessDenied`?
3. What actor, subject, source, and target roles must an IAM event distinguish?
4. Name five event types related to Joiner–Mover–Leaver.
5. Why does `effectiveAt` differ from `occurredAt` and `ingestedAt`?
6. If an HRIS Leaver event arrives 15 minutes late, what must be checked?
7. Why is email insufficient to link HRIS with IdP and SaaS?
8. One person holds two relationships: how do you avoid revoking the wrong tenant?
9. How do `eventId`, `correlationId`, `causationId`, and `aggregateVersion` differ?
10. Why is idempotency needed when a broker uses at-least-once delivery?
11. When Leaver v11 arrives before Mover v10, how should a consumer handle it?
12. What risk does transactional outbox solve? Does it make SaaS transactions atomic?
13. Why can replaying events for analytics cause errors if the same consumer is allowed to provision?
14. What does CloudEvents standardize, and what does it leave unstandardized for identity events?
15. Does OIDC authentication succeeded prove API authorization `PERMIT`?
16. Why should raw JWTs, OTPs, session cookies, and proofing evidence never be logged?
17. Distinguish an application actor from a human subject in a delegated operation.
18. What does `policyVersion` in an event help investigate?
19. Why must SoD events link both approvals and target entitlements?
20. Can a SCIM API response guarantee SaaS sessions have terminated?
21. Which events relate to session revocation during user Leaver?
22. How does service account owner Leaver differ from workload retirement?
23. Where does the bug lie if a PDP returns authorization `DENY` yet the API still executes?
24. Does an audit hash chain guarantee every privileged action was recorded?
25. How do you detect when a logging pipeline was disabled or missed a time window?
26. How does reconciliation distinguish desired, observed, and effective access?
27. Why should permission drift not be auto-fixed by granting extra roles?
28. Which attributes help SIEM link an MFA reset to a subsequent admin role grant?
29. Give three negative tests for forged events, cross-tenant events, and out-of-order events.
30. What must a Java event consumer check beyond DTO schema validation?
31. Design a `workload.credential.rotated` event without leaking secrets.
32. A SCIM target returns `UNKNOWN` during offboarding: how should it be reported?
33. Which KPI measures **effective revocation** rather than just commands sent?
34. Why do event logs require retention, data minimization, and separate access controls?
35. When can a Leaver workflow be considered verified complete?

## 46. Key takeaways

An **identity event** is a structured record of **an occurrence related to an identity, employment relationship, account, authentication, session, permission, or access control**. A trustworthy event must have **clear semantics, an authoritative producer, separated subject/actor, persistent identifiers, tenant/relationship scope, unambiguous timestamps, event/schema/version IDs, and outcome evidence**. **An emitted event does not mean a command executed, an accepted command does not mean access was gained or lost, and target success does not always prove effective access.**

In the **Joiner–Mover–Leaver** model, identity events connect **HRIS/identity proofing, IdP/SSO/OIDC/SAML, IGA/approvals, SCIM, RBAC/ABAC/PBAC, PAM/JIT, service/robot accounts, and resource PEPs** into an auditable chain. To prevent **residual access**, systems need **schema/source validation, identity linking, versioning, idempotency, transactional outbox, anti-spoofing and anti-replay, PII/secrets protection, audit integrity, SIEM correlation, and reconciliation across desired–observed–effective states**. The goal is **the right subject, right access, right time, right source, and evidence that the change was genuinely enforced**, rather than a single "SUCCESS" log line.
