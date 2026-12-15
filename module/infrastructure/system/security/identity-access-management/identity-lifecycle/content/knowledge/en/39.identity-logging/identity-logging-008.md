# Log correlation in IAM: linking identity events across systems

**Log correlation** is the process of **linking event records belonging to the same request, business chain, subject, or access change** to reconstruct what happened across multiple components. In identity management, the question is not merely "Did the IdP log the sign-in?" but also: **"When did an employee change roles, which systems received the event, which permissions were granted or revoked, are old tokens or sessions still usable, and what evidence proves the final decision at the API?"**

This **"Log correlation"** lesson belongs to the **Identity logging** chapter of the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module. The module scope covers **Joiner–Mover–Leaver (JML)** identity management from proofing, account creation, and provisioning to review/revocation upon duty changes—integrating **IdP, SSO, SCIM, RBAC/ABAC, service accounts**, auditing, and reducing **residual access**. Therefore, log correlation must connect **lifecycle events** to **authorization decisions at target applications**, rather than stopping at a ticket or connector status.

**Opening scenario:** at 09:00, employee Mai transfers from payment creation to payment approval. HRIS emits an event; IGA creates a request to remove Creator rights; IdP drops the group; SCIM returns HTTP 204. At 09:07, Finance API still lets Mai create payments using an old session. If logs show only isolated "success" lines, the organization may falsely report revocation succeeded. With correlation, one can link **lifecycle event → grant change → SCIM target account → access token/session → API decision**, separating `APPLIED` at the connector from `VERIFIED DENY` at the Resource Server.

## 1. Goals and limits of log correlation

Log correlation serves many goals, yet conclusions provable from each source must be distinguished:

| Goal | Question to answer | Required evidence |
| --- | --- | --- |
| **Troubleshooting** | Why can't the user sign in after Joiner? | HRIS activation, provisioning, IdP account, SSO request, API error. |
| **Access governance** | Was a role-based grant properly approved and applied? | Request ID, approval, policy version, target readback. |
| **Deprovisioning verification** | Can a Leaver still execute actions? | `EffectiveAt`, revoke events, API/PEP outcomes, `verifiedAt`. |
| **Threat detection** | Is anomalous access or old token abuse occurring? | Login/token issuance, subject/client, source signals, resource actions. |
| **Forensics** | By whom, with which tool, on which object did actions occur? | Trusted actor, session/transaction, resource, event provenance. |
| **SLA/operations** | How long from access change until actually blocked? | `EffectiveAt`, `appliedAt`, `verifiedAt` per target, clock quality. |
| **Compliance/audit** | Who requested, approved, executed, and verified? | Actor roles, approvals, policy, immutable/protected evidence. |

**Log correlation does not automatically equal audit completeness or proof of causality.** Two events sharing a subject or time window may be **unrelated**; a trace showing a request reached an API does not prove the DB transaction committed. Require **trusted correlation keys, clear business links, execution states, and observation scope**.

## 2. Distinguishing log, event, trace, audit record, and metric

| Concept | Target | Example | Limitation |
| --- | --- | --- | --- |
| **Application log** | Runtime or business messages. | "SCIM PATCH completed." | May lack schema, insufficient access proof. |
| **Security event** | Event concerning auth, access, policy. | `LOGIN_FAILED`, `ROLE_REVOKED`. | Single event lacks JML context. |
| **Audit record** | Accountability/decision record with provenance, retention, integrity controls. | Who approved admin request. | Valuable only if source is verified and properly scoped. |
| **Distributed trace** | Spans of one request flow across services. | HR webhook → IGA → connector. | Rarely spans async workflows lasting days. |
| **Metric** | Aggregated measurement. | P95 provisioning latency. | Provides no per-subject record. |
| **Correlation graph** | Events linked via causal/business keys. | Mover event spawned 3 revoke tasks. | Quality depends on identity mapping and link sources. |

For instance, a trace ID links an IGA request to a connector, whereas an **access review campaign** spans weeks and thousands of trace IDs. Conversely, an API request trace with many spans does not tell **which access grant authorized that request** unless systems record business/correlation IDs.

## 3. Log sources across the identity lifecycle

~~~mermaid
flowchart LR
    HR["HRIS / Joiner–Mover–Leaver"] --> IGA["IGA / Access request & approval"]
    IGA --> IDP["IdP / Directory / MFA"]
    IGA --> SCIM["SCIM / Provisioning connector"]
    IDP --> SSO["SSO / OAuth / OIDC / SAML"]
    SCIM --> APP["SaaS / ERP / Local roles"]
    SSO --> APP
    APP --> API["Resource Server / PEP / Domain actions"]
    IGA --> E["Normalized event pipeline"]
    HR --> E
    IDP --> E
    SCIM --> E
    SSO --> E
    APP --> E
    API --> E
    E --> SIEM["SIEM / Audit store / Reconciliation"]
~~~

| Source | Typical events | Potential linking IDs |
| --- | --- | --- |
| **HRIS** | `PERSON_JOINED`, `ROLE_CHANGED`, `EMPLOYMENT_ENDED`. | Stable workforce ID, `lifecycleEventId`, revision. |
| **IGA** | `ACCESS_REQUESTED`, `APPROVED`, `REJECTED`, `REVOKE_PLANNED`. | `RequestId`, `approvalId`, `entitlementId`, `subjectRef`. |
| **IdP** | `ACCOUNT_CREATED`, `AUTH_SUCCESS`, `MFA_CHALLENGED`, `GROUP_REMOVED`. | IdP subject ID, session ID, `requestRef`. |
| **OAuth Authorization Server** | `TOKEN_ISSUED`, `REFRESH_REJECTED`, `GRANT_REVOKED`. | Issuer, `clientId`, `subjectRef`, protected token reference. |
| **SSO/SAML SP** | `ASSERTION_ACCEPTED`, `SESSION_CREATED`, `LOGOUT_PROCESSED`. | Issuer + persistent NameID mapping, SP session ref. |
| **SCIM connector** | `PATCH_SENT`, `PATCH_ACK`, `RETRY_SCHEDULED`. | `JobId`, `operationId`, target `userId`, SCIM `requestRef`. |
| **Target SaaS/ERP** | `ROLE_CHANGED`, `ACCOUNT_DISABLED`, `LOCAL_ACL_UPDATED`. | Target account ID, permission/resource ID. |
| **API/PEP** | `AUTHZ_ALLOW`, `AUTHZ_DENY`, `TRANSACTION_COMMITTED`. | Verified actor, resource, request/trace, policy version. |
| **PAM/CI/CD/workload** | `ROLE_ACTIVATED`, `SERVICE_TOKEN_ISSUED`, `JOB_EXECUTED`. | Principal/workload ID, activation/`runId`, trust context. |
| **Audit/verification worker** | `NEGATIVE_PROBE_RUN`, `REVOKE_VERIFIED`, `COVERAGE_GAP`. | `VerificationId`, `targetId`, `evidenceRef`, `verifiedAt`. |

**Not all sources share the same ID fields or clocks.** The engineering task is **schema normalization and mapping verification**, rather than joining logs on raw email strings.

## 4. Correlation ID, trace ID, span ID, session ID, and subject ID

Different IDs answer **different questions**. Misusing IDs causes false positives or lost investigative trails.

| Field | Proper scope | Conceptual example | What must not be inferred |
| --- | --- | --- | --- |
| **correlationId** | One business operation/workflow or designed request. | `corr-access-4821`. | Always represents one person or proves causality. |
| **traceId** | One distributed trace in tracing systems. | 32 hex chars per W3C Trace Context. | One trace spans a multi-day JML lifecycle. |
| **spanId** | One span/execution segment within a trace. | 16 hex chars per W3C Trace Context. | Used standalone as a stable business ID. |
| **parentSpanId** | Parent-child relation between spans. | Reference from prior request. | Every event in the request is a direct child. |
| **requestId** | One HTTP/API call or message handling attempt. | `req-2026-1042`. | Retries always reuse this ID. |
| **operationId** | One retryable grant/revoke operation. | `op-revoke-782`. | Connector ack proves target `DENY`. |
| **lifecycleEventId** | One business JML event. | `jml-move-142`. | All target updates finished. |
| **subjectId** | Stable principal within one authority. | `person-4821`, `app-report-prod`. | IDs from two issuers/tenants match the same subject. |
| **idpSessionRef** | Login session within IdP scope. | `sess-ref-91`. | State of all SP sessions or access tokens. |
| **oauthGrantRef** | Authorization grant/client connection. | `grant-ref-32`. | Tokens minted from that grant stay active. |
| **tokenRef/jti** | Token reference when present, typically issuer-scoped. | `token-ref-7`. | `jti` always exists or is a secret to store raw. |
| **targetAccountId** | Account ID in target app. | `erp-user-1057`. | Equals email or `workforceId` unless verified. |
| **resourceId** | Business object operated upon. | `payment-2026-150`. | Same object means same transaction attempt. |
| **jobRunId** | One execution attempt of batch/workload. | `run-20261123-0200`. | Retries of the same business operation succeeded. |

### ID coordinate frames

**An ID may be unique only within one scope.** For example, an OIDC subject must be interpreted with **issuer**, a SCIM `userId` with **target system/tenant**, a token `jti` with **issuer/token type** per contract, and a session ID with its issuing system.

~~~text
Canonical principal key (model):
  identityAuthority + tenant + immutableSubjectId

Target account key:
  targetSystem + targetTenant + targetAccountId

Token reference key:
  issuer + tokenType + protectedTokenReference
~~~

**Never use email, `displayName`, username, or IP as a unique identifier key.** Those fields can change, be recycled, traverse NAT, or be shared by multiple users.

## 5. Distinguishing correlation and causation

Two events occurring close together or sharing a user may be **correlated**, yet one did not necessarily **cause** the other.

- **Same subject**: the same principal may sign into three apps within minutes.
- **Same trace**: spans sharing a context usually denote one execution flow, yet context provenance must still be verified.
- **Same business operation**: a Mover event triggers multiple revoke operations clearly linked via parent/business IDs.
- **Same resource**: two people accessing the same payment does not prove one self-approved it.
- **Explicit causation link**: `childEvent.parentEventId = event ID` from a verified source system, paired with workflow revision/operation state.
- **Temporal correlation**: falling in the same time window is a clue, never sole proof.

### A causal relationship model

~~~mermaid
flowchart TD
    H["HR Mover event E1"] -->|causedByEventId| R["IGA revoke request R1"]
    R -->|approvedOperation| O1["SCIM revoke op O1"]
    R -->|approvedOperation| O2["Local ACL revoke op O2"]
    O1 --> A1["SCIM ACK O1"]
    O2 --> A2["ERP API ACK O2"]
    A1 --> V1["Effective-access probe V1"]
    A2 --> V2["Effective-access probe V2"]
    V1 --> S{"All required targets VERIFIED?"}
    V2 --> S
    S -->|Yes| D["JML revoke verified"]
    S -->|No| N["Partial / remediation"]
~~~

**A parent-child chain requires trusted data sources**, never synthesizing causal links from timestamps and common log substrings alone.

## 6. Normalized schema for identity events

Data groups should be structured, versioned, and stored for **audit purposes**, instead of unjoinable free-text log lines.

| Field group | Suggested fields | Reason |
| --- | --- | --- |
| **Event envelope** | `eventId`, `eventType`, `schemaVersion`, `eventSource`, `occurredAt`, `observedAt`. | Identifies an event and measures ingestion lag. |
| **Correlation** | `correlationId`, `traceId`, `spanId`, `parentEventId`, `causationId`, `requestId`. | Links requests and business flows. |
| **Principal** | `actorRef`, `subjectRef`, `principalType`, `authority`, `tenantRef`. | Separates executor from the subject whose access changes. |
| **Application/workload** | `clientRef`, `servicePrincipalRef`, `workloadRef`, `jobRunId`. | Traces non-human actors and delegations. |
| **Authorization** | `action`, `resourceRef`, `entitlementRef`, `policyId`/version, `decision`, `reasonCode`. | Checks `ALLOW`/`DENY` conditions. |
| **Lifecycle** | `lifecycleEventId`, `revision`, `effectiveAt`, `desiredState`, `appliedAt`, `verifiedAt`. | Measures JML execution and real revocation. |
| **Provisioning** | `operationId`, `targetSystem`, `targetAccountId`, `connectorResult`, `readbackResult`. | Separates command ack from actual target. |
| **Security context** | `authenticationMethod`, `assuranceLevel`, `sessionRef`, `protectedTokenRef`. | Analyzes logins/tokens without exposing credentials. |
| **Integrity** | `producerIdentity`, `signature`/`provenanceRef`, `retentionClass`, `classification`. | Trusts sources and governs evidence. |
| **Operational** | `outcome`, `retryAttempt`, `idempotencyKeyRef`, `errorCategory`. | Separates retries, partial failures, and infra faults. |

### Illustrative structured JSON example

~~~json
{
  "schemaVersion": "iam.identity-event.v1",
  "eventId": "evt-000748",
  "eventType": "ACCESS_REVOKE_REQUESTED",
  "eventSource": "iga-workflow",
  "occurredAt": "2026-11-23T02:00:00.100Z",
  "observedAt": "2026-11-23T02:00:00.300Z",
  "correlationId": "corr-mover-4821",
  "causationId": "jml-move-142",
  "requestId": "req-erase-714",
  "traceId": "63f8c43dabdd20c62bb75e10c134bb02",
  "actor": {
    "principalType": "WORKLOAD",
    "authority": "corporate-iam",
    "subjectRef": "iga-provisioner-prod"
  },
  "subject": {
    "principalType": "HUMAN",
    "authority": "corporate-idp",
    "subjectRef": "person-4821"
  },
  "target": {
    "systemRef": "finance-erp",
    "tenantRef": "tenant-vn",
    "accountRef": "erp-user-1057"
  },
  "entitlementRef": "payment.create",
  "lifecycle": {
    "eventRef": "jml-move-142",
    "revision": "32",
    "effectiveAt": "2026-11-23T02:00:00Z"
  },
  "decision": "REVOKE_PLANNED",
  "policyVersion": "finance-access-v6",
  "credentialValueLogged": false
}
~~~

**This schema is illustrative only, not a mandatory standard of OpenTelemetry, SCIM, or any SIEM.** Every reference value must bind to its trust domain, and events require **versions** so consumers never misinterpret changing attributes.

## 7. Which events need `correlationId`, and which need causal links?

A practical choice is recording **both `correlationId` and `causationId`** in asynchronous workflows.

- **`correlationId`**: groups steps of one business request; can span hours and multiple traces.
- **`causationId`/`parentEventId`**: indicates **which event or operation spawned** the current event; emitted by trusted components and preserved across outboxes/queues.
- **`traceId`**: describes technical correlation of one execution trace; propagated via HTTP/gRPC, **never used as the sole business transaction ID**.
- **`operationId`**: identifies a retryable logical action; useful for idempotency.
- **`attemptId`**: distinguishes individual tries, aiding retry and error diagnostics.
- **`resourceRef`**: object inspected/changed; needed when checking self-approval and actual side effects.

### Fan-out and fan-in

~~~text
Business correlation: corr-leaver-2026-42
  ├─ op-disable-idp-1 (attempt 1, attempt 2)
  ├─ op-revoke-scim-erp-1 (attempt 1)
  ├─ op-revoke-scim-crm-1 (attempt 1, attempt 2, attempt 3)
  ├─ op-revoke-token-grants-1
  └─ verification-batch-42
      ├─ targetId=ERP, verifiedAt=...
      ├─ targetId=CRM, status=UNVERIFIED
      └─ targetId=Finance API, verifiedAt=...
~~~

If IGA emits only a "LEAVER COMPLETED" line while CRM stays `UNVERIFIED`, correlation must explicitly display **the incomplete branches** rather than collapsing them into one success.

## 8. Stable identity mapping: linking the same subject across systems

This is often the hardest part of IAM log correlation. HRIS has `workforceId`, IdP has `subjectId`, SaaS has SCIM `id`, ERP has `accountId`, and legacy apps have only usernames. Wrong joins can **attribute person A's actions to person B** or **miss a Leaver's residual access**.

### Identity mapping table with provenance

| Identity domain | Keys to retain | Relationship to canonical subject |
| --- | --- | --- |
| **HRIS** | HR source + stable person ID + employment identity if needed. | Authoritative Joiner/Mover/Leaver events and revisions. |
| **Corporate IdP** | Issuer/directory/tenant + immutable user object ID. | Verified link to workforce/person principal. |
| **OIDC** | Issuer + `sub`, per client contract and pairwise subjects if any. | Never compare `sub` across two issuers or sectors directly. |
| **SAML** | IdP entity ID + NameID/format and SP-contract mapping. | Persistent NameID or target ID must be verified; transient NameID is not stable. |
| **SCIM target** | Target system + tenant + SCIM `id`; `externalId` if used. | `externalId` is often client-managed; verify source/trust. |
| **Legacy** | App namespace + local account key. | Verified link from provisioning or trusted evidence. |
| **Service identity** | Issuer/trust domain + service principal/workload ID. | Owner/team differs from principal; do not treat owner as actor of every request. |
| **Device identity** | Device issuer + immutable device ID/certificate. | Request context only, never replaces human principal. |

### What a link table may contain

~~~text
canonicalSubjectRef
sourceAuthority
sourceTenant
sourceImmutableId
targetSystem
targetTenant
targetAccountId
linkMethod         // HR feed, SCIM provisioning, verified enrollment...
linkConfidence     // VERIFIED or UNVERIFIED; not merely a numeric score
validFrom / validTo
observedAt
linkRevision
provenanceEvidenceRef
~~~

**Never link solely by email, `displayName`, `employeeName`, IP, or user agent.** Emails change or get recycled; IPs share NAT/VPNs; service principals can act on behalf of many users or none at all.

### Pairwise/pseudonymous subjects

Some IdPs issue **pairwise subject identifiers** differing across clients/sectors. Two apps reporting different `sub` values for the same user does not mean two different people; obtain **authoritative mappings from IdP/IGA** rather than guessing from patterns.

### Identity linking over time

A target account can change ownership or be recycled if legacy designs lack immutable IDs. Correlation must respect mapping **`validFrom`/`validTo`**; never apply today's mapping table backward to attribute last year's logs to a new hire. Upon rehire, separate **person identity, employment relationship, and account lifecycle** per source of truth.

## 9. Distributed tracing: W3C Trace Context and OpenTelemetry

Distributed tracing links spans of **one technical request** as it flows from API Gateway through IdP adapters, IGA workflows, and SCIM connectors.

### Trace Context

W3C Trace Context defines HTTP trace propagation using **`traceparent`** and **`tracestate`**. `traceparent` typically encodes **version, trace-id, parent-id, and flags** per standard syntax. OpenTelemetry uses them to propagate context and create spans.

~~~http
POST /internal/provision HTTP/1.1
Host: connector.example.internal
traceparent: 00-63f8c43dabdd20c62bb75e10c134bb02-a8b81fbc6e4a90c2-01
Content-Type: application/json

{"operationRef":"op-revoke-782"}
~~~

This HTTP snippet illustrates formatting only; **trace-id/span-id are neither login secrets nor permission proofs**. Never use untrusted caller-supplied `traceparent` values to authenticate actors.

### Safe usage

1. **Trace context from public edges is security-untrusted.** Gateways may accept, split, or mint new traces per policy; never treat `traceId` as proof the client authenticated with the IdP.
2. **TraceId is not an authorization credential.** Attackers can guess or send arbitrary `traceparent` headers; every PEP must still verify identities/tokens.
3. **Span attributes** must never carry access tokens, passwords, secrets, raw SAML assertions, session cookies, or unnecessary PII.
4. **Sampling** can drop traces. Critical audit events must emit via paths independent of trace sampling.
5. **Long-running workflows** span multiple traces; `correlationId` and causation links preserve continuity across attempts and days.
6. **Async queue propagation** requires selecting context fields, trace links, and message metadata per contract; never assume HTTP context survives across every queue automatically.
7. **Cross-trust-boundary propagation** must sanitize baggage/`tracestate`; never elevate client-asserted roles/PII to trusted attributes.
8. **High-cardinality data** like `subjectId` should not be stuffed indiscriminately into metric labels causing load and privacy risk; dedicated audit stores can hold protected refs per policy.

### Trace links instead of a fake parent–child tree

An aggregated job triggered by **multiple events** or a retried message on a new worker can use **span links** instead of forcing all spans into one parent chain. Business causality still rests on **`eventId`/`operationId`**, not trace topology alone.

## 10. Correlation across message queues, retries, and asynchronous jobs

IAM routinely runs asynchronously: HR webhook → queue → IGA → connector → SCIM → reconciliation. Steps involve retries, dead-letter queues, compensation, or manual approvals. Relying solely on the initial HTTP call's `requestId` is **insufficient**.

### Illustrative message envelope

~~~json
{
  "messageId": "msg-5821",
  "eventId": "evt-mover-42",
  "eventType": "JML_MOVER",
  "eventRevision": 18,
  "correlationId": "corr-mover-4821",
  "causationId": "evt-hr-1009",
  "operationId": "op-revoke-creator-7",
  "attemptId": "attempt-1",
  "targetRef": "erp-vn",
  "subjectRef": "person-4821",
  "occurredAt": "2026-11-23T02:00:00Z"
}
~~~

### Separating logical operation from delivery attempt

| Component | On retry | Why |
| --- | --- | --- |
| **Business `correlationId`** | Usually unchanged. | All attempts belong to the same business request. |
| **`operationId`/idempotency key** | Unchanged for the same logical operation. | Prevents double-writing or duplicate revocations. |
| **`attemptId`** | New ID per execution attempt. | Tracks attempt counts and failure causes. |
| **Message delivery ID** | May change per broker. | Brokers do not guarantee business operation identity. |
| **`traceId`** | May match or differ by tracing design. | Never use as default idempotency key. |
| **Lifecycle revision** | Unchanged when retrying the same event. | Blocks stale events from renewing grants. |

### Out-of-order and duplicate events

Suppose Leaver revision 42 disabled the account, then Mover revision 41 arrives late. Log correlation must show **the late event was skipped due to stale revision**, rather than spawning a `"ROLE_GRANTED success"` branch contradicting current state. Provisioning systems must **enforce business ordering/current state**; log correlation detects and proves issues rather than preventing bugs by itself.

### Dead-letter queues

A SCIM operation failing repeatedly and landing in a DLQ must preserve **`operationId`, `subjectRef`, `targetRef`, `correlationId`, attempt history, and error class**. When handled manually from the DLQ, link the event back to the same business operation and log the **operator identity**. Never fire an unlinked fresh request and declare the original operation succeeded.

## 11. Time and reliability: `occurredAt`, `observedAt`, `effectiveAt`, `verifiedAt`

Event chains across systems **do not always sort accurately by timestamps** when clocks drift, queues lag, or logs ingest in batches.

| Milestone | Meaning | Source |
| --- | --- | --- |
| **`occurredAt`** | When the source states the event occurred. | Producer clock; record trust/clock health. |
| **`observedAt`/`ingestedAt`** | When the collector received/wrote the event. | Logging pipeline. |
| **`effectiveAt`** | When policy states access should start or cease. | HRIS/IGA business source. |
| **`approvedAt`** | When the approval decision was recorded. | IGA approval service. |
| **`appliedAt`** | When the connector/target executed the change. | Target readback or system event. |
| **`verifiedAt`** | When PEP evidence proved desired behavior. | Verification engine/target. |
| **`expiredAt`** | When token/grant/session actually expired per policy. | AS/PAM/target. |
| **`resolvedAt`** | When incident/remediation closed per process. | Incident system; does not replace `verifiedAt`. |

### Clock and ordering example

~~~text
10:00:00.000Z  HRIS Mover effectiveAt.
10:00:01.000Z  IGA emits revoke operation.
10:00:02.000Z  SCIM connector returns ACK.
10:00:04.000Z  ERP reports role update.
10:00:05.000Z  API PEP still ALLOWS (old token/session).
10:00:09.000Z  API PEP DENIES and no side effects verified.
10:00:10.000Z  Collector receives delayed SCIM log.
~~~

Sorting solely by **ingestion time** places the SCIM event after API `DENY`, inverting apparent order. Keep **both `occurredAt` and `observedAt`**, use causation IDs and revisions/sequences, and record **clock uncertainty** when sources are unsynchronized.

### Time recommendations

- Store timestamps in **ISO 8601 UTC with explicit offset**; UIs can render local timezones for operators.
- Synchronize clocks via platform-appropriate mechanisms; monitor **clock drift**.
- Never claim millisecond precision when sources offer only second resolution or drifted clocks.
- Separate **SLA latency** (`verifiedAt - effectiveAt`) from **ingestion delay** (`observedAt - occurredAt`).
- When a source timestamp is missing or untrusted, report **uncertainty** instead of silently rounding or substituting collector time.

## 12. Joiner: correlating identity proofing, account creation, and activation

A Joiner activates only after authoritative sources confirm identity, employment/start date, and required approvals. Correlation must span **desired account state** and **actual access**.

~~~mermaid
sequenceDiagram
    participant H as HRIS
    participant I as IGA
    participant D as IdP
    participant S as SCIM Connector
    participant A as SaaS Target
    participant V as Verification
    H->>I: JOINER event + effectiveAt + revision
    I->>I: Resolve baseline RBAC/ABAC + approvals
    I->>D: Create account, set activation policy
    I->>S: Provision target account / groups
    S->>A: SCIM create/update
    A-->>S: HTTP response + target account ref
    I->>V: Verify target account/entitlements & pre-start deny
    V->>A: Authorized probes before/after activation
    A-->>V: Expected DENY / ALLOW
    V-->>I: Verified evidence per target
~~~

### Relevant events

- **`IDENTITY_PROOFED`**: identity verification met criteria (omit full documents/biometrics).
- **`HR_JOINER_APPROVED`**: HRIS source, `employmentRef`, `effectiveAt`.
- **`ACCOUNT_PROVISIONING_REQUESTED`**: canonical subject, `targetSystem`, `targetAccountRef`, role bundle.
- **`ACCOUNT_CREATED`/`SCIM_ACKED`**: target account ID, yet not proof the user can sign in.
- **`ROLE_GRANTED`**: permission scope, `approvalId`, policy version, actual outcome.
- **`SSO_AUTH_SUCCEEDED`/`FAILED`**: IdP/`sessionRef`, accurate user mapping.
- **`API_AUTHZ_ALLOWED`/`DENIED`**: effective action/resource/tenant, account status.
- **`JOINER_VERIFIED`**: aggregate target coverage, pre/post-start access tests.

### An easily missed case

An account is pre-provisioned before the start date to configure a device. If API/SSO lets the employee access sensitive data **before `effectiveAt`**, correlation must catch the gap between **account exists** and **authorized activation**. Pre-creating the account is not inherently wrong if policy allows pre-provisioning; **accessing before approved effective time** is the defect.

## 13. Mover: tying together old roles, new roles, stale tokens, and SoD

Mover is complex because it requires knowing **which rights to revoke, keep, and grant**, while blocking **overlap** if forbidden by SoD.

### Data chain to correlate

1. **`HR_ROLE_CHANGED`**: subject, old/new job role, `effectiveAt`, revision.
2. **`IGA_DESIRED_ENTITLEMENTS`**: `toRevoke`/`toKeep`/`toGrant` permissions.
3. **`ACCESS_REVIEW`/`APPROVAL`**: who approved and under which policy version.
4. **`ROLE_REVOKE_REQUESTED`**: target, account, entitlement, `operationId`.
5. **`SCIM`/`GROUP_UPDATED`**: connector state and target readback.
6. **`TOKEN_ISSUED_BEFORE_MOVER`**: protected `tokenRef`, audience, scope, `exp` if available.
7. **`TOKEN`/`SESSION_BEHAVIOR`**: API calls using old access past `effectiveAt`.
8. **`ROLE_GRANT_NEW`**: activated only per sequencing/SoD rules.
9. **`API_NEGATIVE_PROBE`**: old access `DENY`, no unauthorized side effects.
10. **`MOVER_VERIFIED`**: all required targets pass; unresolved targets yield `PARTIAL`.

~~~mermaid
flowchart TD
    E["Mover event E-42"] --> O["IGA desired delta"]
    O --> R["Revoke Creator at IdP + ERP local ACL"]
    R --> C{"Target readback & current PEP DENY?"}
    C -->|No| B["Block Approver activation if SoD requires"]
    C -->|Yes| G["Grant/activate Approver"]
    G --> T{"Transaction SoD checks?"}
    T -->|Yes| V["ALLOW valid cases; DENY self-approval"]
    T -->|No| X["Remediation / risk escalation"]
    V --> Z["Mover verified + audit"]
~~~

### Do not confuse "role revoked" with "token unusable"

IdP removes the group at 09:01, yet a JWT issued at 08:55 remains valid until 09:25. If APIs inspect only claims inside the JWT, **`ROLE_REVOKED` at the IdP and `API_AUTHZ_ALLOWED` can coexist**. Correlation measures the **residual access window**, while policies/PEPs are required to actually block calls.

## 14. Leaver: correlation from offboarding to verified deny

For Leavers, systems must uncover **all access paths** the subject still holds: IdP/SSO, refresh/access tokens, app-local accounts, direct ACLs, SaaS PATs, VPN, PAM, database roles, and workload secrets under their control.

### Lifecycle evidence tree

~~~text
LEAVER event + verified subject + effectiveAt
  ├─ IdP disabled + no new sign-in / token issuance
  ├─ SSO/SP session termination checks
  ├─ Refresh grants revoked
  ├─ Access token current-state/RS checks
  ├─ SaaS SCIM disable + target readback
  ├─ Application-local ACL/role removal
  ├─ PAT/API keys and database/local credentials
  ├─ PAM sessions and privileged activations
  ├─ Repository/vault/CI-CD access to workload secrets
  └─ Verification per required target: DENY + no side effect
~~~

### Scenarios to distinguish

| Situation | Correlation outcome | What not to conclude |
| --- | --- | --- |
| HRIS Leaver effective, IdP disable ACK. | Lifecycle accepted / IdP applied. | Every SaaS/API denied access. |
| SCIM 204 returned, ERP local role persists. | Connector applied yet target gap remains. | "Revocation 100% succeeded." |
| Refresh token revoked, old JWT still ALLOWS. | Partial access containment. | Access tokens invalidated instantaneously. |
| SaaS PAT still calls export. | Residual access / incident candidate. | SSO logout resolved it. |
| API 503 during verification. | `UNVERIFIED` (outage). | Authorization returned `DENY`. |
| Access test `DENY` passes, app logs other 401s. | Evidence for the specific tested path. | Full target coverage without testing other paths. |
| Owner leaves yet workload runs validly. | Transfer service ownership + revoke human access. | Must auto-delete live business applications. |

### Never let reports hide unfinished branches

Dashboards should explicitly expose **completed targets, unverified targets, residual ALLOWs, policy exceptions, and owners/SLAs**, instead of a single "Leaver done" flag merely because the workflow scheduler finished.

## 15. SSO, OAuth/OIDC, SAML, and session/token correlation

For logins and API calls, avoid conflating **IdP sessions, Service Provider sessions, OAuth authorization grants, refresh tokens, access tokens**, and business transactions. Each has its own lifecycle and log source.

~~~mermaid
sequenceDiagram
    participant U as Human user
    participant APP as Client / SP
    participant IDP as IdP / Authorization Server
    participant RS as Resource Server / API
    participant AUD as Audit
    U->>APP: Open application
    APP->>IDP: Authorization / SSO request
    IDP->>AUD: AUTHN event + IdP session reference
    IDP-->>APP: Code/assertion per flow
    APP->>IDP: Token request if OAuth/OIDC
    IDP-->>APP: Access token + optional refresh token
    APP->>RS: Resource request + access token
    RS->>AUD: TOKEN_VALIDATED / AUTHZ_DECISION
    RS-->>APP: Business outcome
~~~

### Minimum correlation chain

| Event | Fields to link | Pitfall to avoid |
| --- | --- | --- |
| `AUTH_STARTED` | IdP issuer, client, auth `requestRef`, trace. | User already authenticated. |
| `AUTH_SUCCESS` | Issuer+subject, auth method, `sessionRef`, client, `occurredAt`. | All apps created sessions. |
| `MFA_CHALLENGE` / `STEP_UP` | Subject, session, `challengeRef`, assurance context. | MFA replaces SoD/authorization. |
| `OIDC_CODE_EXCHANGED` | Client, `grantRef`, token issuance ref, audience/scopes. | Authorization code/ID token is an API access token. |
| `TOKEN_ISSUED` | Issuer, subject/client, protected `tokenRef`, audience, `exp`. | RS actually saw the token. |
| `API_AUTHZ_ALLOW`/`DENY` | RS, trusted subject, action, resource, `tokenRef` if any, `policyVersion`. | Valid token implies action is permitted. |
| `LOGOUT`/`SESSION_TERMINATED` | IdP/SP `sessionRef`, action scope. | All access tokens globally revoked. |

### Linking via OIDC

An **issuer + `sub`** pair must follow the exact OIDC contract, incorporating client/sector if the provider uses pairwise subjects. Never use email to conclude subjects across two clients belong to one account without authoritative mapping.

### Linking via SAML

SAML includes **assertion/response/request IDs, IdP/SP entity IDs, and NameID** formats. A **transient NameID** is unstable across an account lifecycle; mapping to target accounts requires contract/provenance. Never log raw SAML assertions, as they can carry sensitive attributes and authentication proofs.

### Token IDs and protecting credentials

If tokens include `jti` and the issuer permits protected-reference correlation, log verified metadata. Never log raw bearer tokens to ease joins. If extracting a token reference, use a **safe identifier or managed-key HMAC** per policy; handle absent `tokenRef`s and correlation-key rotation lifecycles.

## 16. SCIM provisioning: correlating ACK, readback, and effective access

SCIM manages Users/Groups, yet **an HTTP 200/204 does not prove all effective access is gone**. Beyond SCIM, targets may hold roles, ACLs, OAuth sessions, or standalone API keys.

### Operation chain to track

~~~text
IGA event:
  accessRemovalOperationId = op-revoke-42
  targetAccountId = finance-saas-user-1057
  entitlement = FinanceCreator

Connector:
  attemptId = op-revoke-42-attempt-1
  SCIM PATCH /Users/{targetId} or group membership update
  response status = 204

Target:
  change event / target readback
  current group membership = removed

PEP:
  user tries payment.create using old session/token
  decision = DENY or ALLOW

Verification:
  verifiedAt + action + reason + no side effect
~~~

### Pitfalls causing wrong conclusions

- **`operationId`** must stay stable across retries; **`attemptId`** changes to investigate send counts.
- **Target account IDs** returned by targets must map back to canonical subjects via verified links.
- **IdP group removed** and **app-local permission removed** are distinct events.
- **HTTP success** shows the connector processed the call per contract, not that PEPs blocked access.
- **SCIM bulk/partial failures** must be tracked per item, not solely by batch HTTP status.
- **Rate limiting and retries** can delay completion; never treat request time as `appliedAt`.
- **SCIM `active=false`** does not guarantee immediate revocation of all API access tokens and local PATs.
- **Out-of-band manual role grants** at targets cause desired and actual states to diverge.

### Three-tier evidence

| Tier | Evidence | Honest status |
| --- | --- | --- |
| Connector command | PATCH/DELETE request + target ACK. | `REQUEST_ACCEPTED`/`APPLIED` per contract. |
| Configuration readback | Membership/role/account status read back. | `TARGET_STATE_CONFIRMED`. |
| Enforcement test | API/PEP `DENY`s revoked action in scope. | `VERIFIED_DENY` with positive control and no side effects. |

A system lacking readback or probe capability must be recorded as `UNVERIFIED` with a compensating plan; never auto-promote to verified by waiting a fixed number of minutes.

## 17. Access requests, approvals, and review campaigns: finding true accountability

Not only the subject needs correlation. Provisioning flows involve **requester, beneficiary, approver, executor, and verifier**, which must never silently merge into one principal.

| Role | Event field | Example |
| --- | --- | --- |
| **Requester** | `requesterSubjectRef`. | Employee submitting an access request. |
| **Beneficiary** | `beneficiarySubjectRef`. | Person/account receiving access. |
| **Approver** | `approverSubjectRef`, `approvalDecisionRef`. | Manager or data owner per policy. |
| **Provisioner** | `executorPrincipalRef`, `connectorRunRef`. | IGA service principal applying access. |
| **Policy owner** | `policyId`/version, `ownerRef`. | IAM/Security maintaining the rule. |
| **Verifier** | `verifierPrincipalRef`, `evidenceRef`. | Test worker or independent auditor. |

### Self-approval example

~~~text
accessRequestId = ar-2026-41
requester = person-19
beneficiary = person-19
approver = person-19
entitlement = finance.admin
decision = APPROVED
~~~

Under policies forbidding self-approval, correlation engines must flag **requester/beneficiary and approver sharing the same stable subject**, regardless of differing trace IDs across request and approval. Linking approvals solely by `managerEmail` risks misses when email aliases or display names differ.

### Permissions altered after approval

A request approved for `READ` where the connector executes `ADMIN` is an **approved-vs-applied delta**. Correlation must preserve **approved snapshot/digest, entitlement version, and target readback** to catch erroneous grants. An "approval success" log does not justify whatever role the target holds.

### Multi-month access reviews

A review campaign can span days, multiple reviewers, apps, and operations. `campaignId` links the campaign, `reviewItemId` links each subject's entitlement, `decisionId` links the choice, and `operationId` links the revoke/provision execution. Never use a single `correlationId` as the idempotency key for the entire campaign.

## 18. RBAC/ABAC, PEPs, and permission decision logs

**RBAC** assigns permissions by role; **ABAC** adds subject/resource/environment conditions. When an API returns `ALLOW`/`DENY`, record **the references used in the decision** without leaking sensitive data.

### Sample decision event

~~~json
{
  "eventType": "AUTHZ_DECISION",
  "eventId": "evt-authz-991",
  "correlationId": "corr-pay-2026-155",
  "requestId": "req-api-331",
  "resourceServer": "finance-api",
  "actor": {
    "authority": "corporate-idp",
    "subjectRef": "person-4821"
  },
  "action": "payment.approve",
  "resourceRef": "payment-2026-155",
  "tenantRef": "tenant-vn",
  "evaluatedPolicy": {
    "policyId": "finance-approval",
    "version": "7"
  },
  "effectiveRoleRef": "FinanceApprover",
  "decision": "DENY",
  "reasonCode": "SOD_SELF_APPROVAL",
  "resourceStateRef": "payment-version-18",
  "sideEffectsCommitted": false,
  "occurredAt": "2026-11-23T02:03:42Z"
}
~~~

### What to log vs. what to avoid

- **Log:** policy ID/version, action/`resourceRef`, tenant, trusted actor, evaluated condition references/`reasonCode`, `ALLOW`/`DENY`/`INDETERMINATE`, request/transaction ID.
- **Avoid:** full payment data, patient data, secrets, raw access tokens, unredacted attributes, passwords, MFA seeds.
- **When ABAC depends on dynamic attributes:** log **protected value references/attribute versions** or minimal auditable metadata; never duplicate full profiles.
- **When multiple PDPs/PEPs exist:** log the **policy decision** at the PDP and the **enforced outcome** at the PEP to expose gaps.
- **When PEP precedes transaction commit:** also log business outcomes/side effects from domain services; "authorization allowed" does not equal "payment approved."
- **When background workers bypass PEP:** detect missing-event paths and cross-check business transactions/audits.

### Transaction-level SoD rules

Someone may no longer hold the Creator role yet remain `createdBy` on a historical payment. Correlation must join **transaction actor history** to authorization events, not just role assignment history. Use stable principal IDs, never client-asserted emails.

## 19. Service accounts, workload identities, and delegated actions

Log correlation for **non-human identities** is harder because a service principal may handle thousands of requests on users' behalf or run autonomously without any user.

| Identity/context | Question to resolve | Example |
| --- | --- | --- |
| **Technical actor** | Which credential/principal actually called the API? | `finance-report-worker-prod`. |
| **Originating human actor** | Did a person trigger this operation? | `person-4821` started the job. |
| **Delegation context** | Is the workload acting for a user via valid grant? | OBO/token exchange, verified user. |
| **Runtime provenance** | Is the pod/VM/CI runner in an approved trust domain? | Namespace + ServiceAccount + issuer. |
| **App owner** | Who owns the lifecycle? | `finance-platform` team. |
| **Affected subject** | Whose account is the workload modifying? | `user-target-208`. |
| **Resource target** | Which action on which API/DB/tenant? | `reports.read` tenant VN. |

### Illustrative event with both human and workload

~~~json
{
  "eventType": "IAM_ROLE_PROVISIONED",
  "actor": {
    "principalType": "WORKLOAD",
    "principalRef": "iga-connector-prod"
  },
  "initiator": {
    "principalType": "HUMAN",
    "principalRef": "person-4821",
    "delegationStatus": "VERIFIED"
  },
  "subject": {
    "principalType": "HUMAN",
    "principalRef": "person-7702"
  },
  "target": {
    "app": "erp",
    "role": "InvoiceReader"
  },
  "approvalRef": "ar-208",
  "operationId": "op-grant-208"
}
~~~

**Never populate `initiator` with the service account's owner** if a scheduler ran the job with no human initiator. When only a business sponsor exists, record **sponsor/owner** distinct from **actual actor**. If user context arrives in an unauthenticated header, mark `UNTRUSTED` and never use it as actor for SoD checks.

### Workload tokens and trust

When OAuth client credentials or workload federation mint tokens for jobs, issuance events must link **issuer, client/service principal, audience, grant ref, workload subject, and trust policy version**. If a job is decommissioned yet old trust still mints tokens, correlation must detect **new token issuance after decommission**, not just the principal vanishing from a directory.

## 20. Correlation across batch jobs, cron, and CI/CD

A batch job may involve:
- **Scheduler/control-plane identity** editing schedules or spawning Jobs.
- **Runtime principal** (OS account/Kubernetes ServiceAccount) running code.
- **Downstream client/service principal** calling APIs/DBs.
- **Human owner/operator** updating the job or handling incidents.

These IDs need clear relationships; a **`jobRunId`** differs from a **business idempotency key**, because one business operation can span multiple retries.

### Retry log example

~~~text
businessOperation = settle-20261123-vn
jobRunId = batch-run-910
attemptId = try-1
result = TIMEOUT_AFTER_REQUEST

businessOperation = settle-20261123-vn
jobRunId = batch-run-911
attemptId = try-2
result = ALREADY_COMMITTED
reconciliationEvidence = settlement-ref-581
~~~

Without linking attempts via **`businessOperation`/`idempotencyKey`**, SIEM may treat them as two separate transactions. Yet **sharing an idempotency key does not prove the bank/DB guaranteed exactly-once effects**; transaction/reconciliation evidence is required.

### CI/CD and control privileges

Logs must correlate **repository commits, release approvals, pipeline runs, workload principals, trust bindings, and deployment outcomes**, verifying whether someone editing pipelines could mint/exfiltrate tokens and bypass SoD. Never log raw GitHub/GitLab tokens or cloud STS credentials.

## 21. Pipeline for collecting, normalizing, and storing logs

A typical correlation architecture spans **producer instrumentation → secure collectors/agents → normalizers/enrichers → event stores/SIEM → queries/detections → audit evidence**.

~~~mermaid
flowchart LR
    SRC["HRIS, IGA, IdP, SCIM, App, API"] --> COL["Collector / Ingestion"]
    COL --> VAL["Schema validation + provenance"]
    VAL --> RED["Sensitive-field redaction / classification"]
    RED --> ENR["Identity link + context enrichment"]
    ENR --> STORE["Protected event store / SIEM"]
    STORE --> DET["Detections / Correlation queries"]
    DET --> CASE["Incident / Remediation case"]
    STORE --> AUD["Audit evidence / retention"]
~~~

### Requirements to guarantee

1. **Data loss awareness:** producers/collectors can drop logs, so track gaps, backlogs, dropped events, and coverage.
2. **At-least-once delivery:** records may duplicate; use **`eventId` deduplication** without erasing genuinely distinct attempts.
3. **Provenance:** authenticate sources/connectors (mTLS, agent identity, signatures/trusted systems where applicable) before using events for incident decisions.
4. **Schema validation:** unknown `eventType`/versions must never silently map to new meanings.
5. **Redaction:** strip secrets/PII early at ingress; never hide only on dashboards while storing raw tokens in data lakes.
6. **Integrity:** RBAC for ingest/query/admin, retention/immutability/WORM or tamper-evidence per risk.
7. **Time quality:** preserve `occurredAt` and `ingestedAt`; flag clock drift/late events.
8. **Partitioning/indexing:** query by tenant/issuer/`correlationId`/`resourceRef` without exposing multi-tenant data.
9. **Access reviews:** log admins must not implicitly edit policies or delete evidence of their own actions.
10. **Resilience:** during SIEM downtime, maintain buffering/failure telemetry and replay plans, never bypassing authz when logging fails.

### Do not turn SIEM into the "source of truth" for provisioning

Event stores are **observational copies** with lag. They suit finding leads, investigations, and reconciliation; **runtime authorization** requires authoritative current rights and dedicated semantics. Never use "no `REVOKE` event seen in SIEM" to re-grant access, or "`REVOKE` event seen" to assume APIs are Denying.

## 22. Integrity, privacy, and log retention limits

Identity logs contain **personal data, device details, network addresses, MFA events, sensitive roles, and employment metadata**. Correlation boosts analytical power while increasing personal-data linkability, requiring **purpose limitation, data minimization, access controls, and retention** per applicable policies/laws.

### Safeguards

| Measure | Purpose | Note |
| --- | --- | --- |
| **Stable internal refs** | Join events without exposing full emails. | Still personal data if linkable. |
| **HMAC/keyed pseudonymization** | Build protected correlation refs across authorized sources. | Needs key rotation/versions; avoid raw hashes on low-entropy data like emails. |
| **Token/secret redaction** | Prevent logs from becoming credential stores. | Redact across traces, dumps, and edge logs too. |
| **Field-level access/RBAC** | SOC sees signals, auditors see evidence, support sees minimum. | Never share all raw logs for convenience. |
| **Tenant isolation** | Prevent tenant A analysts from querying tenant B data. | Check index/query joins, exports, and dashboards. |
| **Append-only/tamper-evidence** | Detect unauthorized editing/deletion of evidence. | Immutable storage still needs key/role governance. |
| **Retention/deletion policies** | Do not keep raw auth data indefinitely. | Support legal holds when valid, separating audit facts from payloads. |
| **Access logging on log store** | Know who queried/exported identity logs. | SoD between production admins and audit admins. |

### Pseudonymization is not full anonymization

Even with `subjectRef` HMAC-hashed, an analyst with access to mappings or rich contextual fields can still identify the person. Never claim data is "anonymous" merely because email was removed. Key rotation must balance **historical joinability** against access bounds and purpose; protect correlation keys as sensitive assets.

### Never log authentication secrets

**Do not log** passwords, password reset tokens, OTPs, MFA seeds, access/refresh tokens, raw session cookies, client secrets, private keys, API keys, or full SAML assertions. If linking token issuance and usage is required, use a **designed issuer-bound protected reference** logging only permitted metadata.

## 23. Detecting suspicious behavioral chains via correlation rules

Correlation rules typically combine **JML events, authorization decisions, and resource actions**. Rules need **time bounds, trusted sources, deduplication, suppression, and triage logic** to prevent false-alarm floods.

| Rule | Correlated signals | Meaning |
| --- | --- | --- |
| **Leaver access past `effectiveAt`** | Effective `HR_LEAVER` + `API_AUTHZ_ALLOW` for same verified subject at required RS afterward. | Residual access may be actively used. |
| **Mover old-role usage** | `ROLE_REVOKE_REQUIRED` + old-permission action still `ALLOW`. | Stale token, ACL, policy cache, or target drift. |
| **New token after disable** | `IDP_DISABLED`/`CLIENT_DISABLED` followed by `TOKEN_ISSUED` outside approved exceptions. | Unsynced issuance policy, alternate trust, or event chronology issue. |
| **Self-approval** | Requester/beneficiary and approver match stable subject per rule. | Approval SoD violation. |
| **Creator approves own payment** | `PAYMENT_CREATED` and `PAYMENT_APPROVED` share actor/resource per business rules. | Transaction-level SoD violation candidate. |
| **Service principal access after decommission** | `APP_DECOMMISSIONED` + token issuance/`API_ALLOW` for old workload. | Orphaned credential/trust. |
| **Privileged grant without approval** | Target `ROLE_GRANTED` lacking a valid in-scope approved snapshot. | Out-of-band grant or audit gap. |
| **SCIM ack without target change** | `PATCH_ACKED` yet readback still shows old rights past SLA. | Connector success differs from actual state. |
| **SCIM retry flood** | Single `operationId` shows many attempts/429/5xx, still un-`VERIFIED`. | Backlog, rate limiting, or stalled progress. |
| **Anomalous session sequence** | `SessionId` used post-logout or across incompatible client contexts. | Possible residual token/session or bad mapping; investigate. |
| **Audit tampering** | Logging config changes/deletions near privileged actions. | Potential cover-up; inspect provenance and role context. |
| **Unresolved account mapping** | Active `targetAccountId` lacks verified subject/owner. | Orphan identity; never assign arbitrarily to someone else. |

### Detection sequence

1. **Choose source of truth** for triggers: HRIS `effectiveAt`, IGA revision, target API outcome.
2. **Define stable join keys**, including authority/tenant/time validity.
3. **Set time windows** and appropriate ingestion/propagation grace periods.
4. **Verify event types and schema versions** prior to joining.
5. **Separate `ATTEMPT`, `ACK`, `APPLIED`, `VERIFIED`**, never merging them.
6. **Check approved exceptions/maintenance windows**, without waiving hard SoD.
7. **Require outcome evidence**: PEP `ALLOW` + side effects before asserting successful breach.
8. **Emit alerts with minimal context**: `subjectRef`, target, action, `eventRef`, `evidenceRef`, owner.
9. **Suppress duplicates** via stable business incident keys while retaining all meaningful attempts.
10. **Learn from false positives** by updating policies/mappings instead of simply disabling detections.

### Never infer fraud from a single deny event

An `AUTHZ_DENY` for a Leaver may prove controls are working, not a breach. An `AUTHZ_ALLOW` for an out-of-scope resource must be investigated via **trusted actor/resource sources**. "Insufficient scope" events may reflect client bugs rather than attacks.

## 24. SQL: joining JML events with API decisions

To illustrate the algorithm, assume two tables—`normalized_identity_event` and `api_authorization_event`—each already:
- Schema-normalized with verified identity mappings.
- Isolated by tenant/authority; subject references are never mixed across issuers.
- Carrying `occurredAt`, `observedAt`, `effectiveAt`, event IDs, and policy versions.
- Categorizing decision/authn results per source semantics.

### Minimal logical schema

~~~sql
-- PostgreSQL-style SQL pseudocode.
-- Table/type names are illustrative, not a standard SIEM schema.

-- normalized_identity_event:
-- event_id, event_type, event_revision,
-- subject_authority, tenant_id, canonical_subject_id,
-- correlation_id, target_id, entitlement_id,
-- effective_at, occurred_at, observed_at

-- api_authorization_event:
-- event_id, request_id, resource_server, target_id,
-- subject_authority, tenant_id, canonical_subject_id,
-- action_id, resource_id,
-- decision, occurred_at, observed_at, correlation_id
~~~

### Finding API `ALLOW` after Leaver `effectiveAt`

~~~sql
WITH latest_leaver AS (
    SELECT
        subject_authority,
        tenant_id,
        canonical_subject_id,
        MAX(effective_at) AS leaver_effective_at
    FROM normalized_identity_event
    WHERE event_type = 'HR_LEAVER_EFFECTIVE'
    GROUP BY subject_authority, tenant_id, canonical_subject_id
)
SELECT
    l.canonical_subject_id,
    l.tenant_id,
    l.leaver_effective_at,
    a.resource_server,
    a.action_id,
    a.resource_id,
    a.event_id AS api_event_id,
    a.occurred_at AS api_occurred_at
FROM latest_leaver l
JOIN api_authorization_event a
  ON a.subject_authority = l.subject_authority
 AND a.tenant_id = l.tenant_id
 AND a.canonical_subject_id = l.canonical_subject_id
 AND a.occurred_at >= l.leaver_effective_at
WHERE a.decision = 'ALLOW';
~~~

### What this query does *not* prove yet

- Using `MAX(effective_at)` does not fully handle rehires or new employment relationships. Production needs **temporal valid intervals/current lifecycle revisions** matching exact employment/account epochs.
- A user might hold an approved exception/legal hold or a remapped principal; inspect **policy context** rather than treating every row as a confirmed breach.
- API `ALLOW` logs usually indicate authorization decisions, not business transaction commits; join `TRANSACTION_COMMITTED` when needed.
- If API logs are missing, an empty result **does not prove the Leaver was blocked**.
- If clocks skew, evaluate the `effectiveAt` boundary using uncertainty and sequence evidence.
- Target/local accounts lacking `VERIFIED` links miss joining to canonical subjects; surface coverage gaps instead of ignoring them.

### Avoiding Cartesian joins and duplicate events

Event streams carry retries and duplicate deliveries. Never join **solely by subject** without **target/tenant/time/policy filters**. When selecting single events, prefer **stable `eventId` + source/version + business operation** rather than blindly applying `DISTINCT` over records and losing key attempts.

## 25. SQL: comparing revocation requests, target readbacks, and verification

Assume `revocation_operation` and `revocation_target_evidence` tables storing per-target revocation actions:

~~~sql
-- PostgreSQL pseudocode.
-- revocation_operation:
-- operation_id, correlation_id, canonical_subject_id,
-- target_id, entitlement_id, effective_at, sla_deadline

-- revocation_target_evidence:
-- evidence_id, operation_id, target_id, evidence_type,
-- status, observed_at, verified_at, source_event_id

SELECT
    o.operation_id,
    o.correlation_id,
    o.canonical_subject_id,
    o.target_id,
    o.entitlement_id,
    o.effective_at,
    MAX(CASE
          WHEN e.evidence_type = 'CONNECTOR_ACK'
          THEN e.observed_at
        END) AS last_connector_ack,
    MAX(CASE
          WHEN e.evidence_type = 'TARGET_READBACK'
               AND e.status = 'REMOVED'
          THEN e.observed_at
        END) AS target_removed_at,
    MIN(CASE
          WHEN e.evidence_type = 'EFFECTIVE_ACCESS_PROBE'
               AND e.status = 'VERIFIED_DENY'
          THEN e.verified_at
        END) AS first_verified_deny_at
FROM revocation_operation o
LEFT JOIN revocation_target_evidence e
  ON e.operation_id = o.operation_id
 AND e.target_id = o.target_id
GROUP BY
    o.operation_id, o.correlation_id,
    o.canonical_subject_id,
    o.target_id, o.entitlement_id,
    o.effective_at;
~~~

### Interpretation

- **`last_connector_ack`** is when the connector received an ack; it does not prove PEP denial.
- **`target_removed_at`** is when target configuration was read back; old tokens/sessions may still work.
- **`first_verified_deny_at`** is evidence of the first probe `DENY` on the tested path. Proving **across all required targets** requires path inventories and coverage, not one evidence row.
- `MIN` finds the initial point, yet production may require **sustained `DENY`**, target node coverage, all relevant entitlements, and checks after rollbacks/re-grants.
- Rows with `NULL` `first_verified_deny_at` are not successes; they require `UNVERIFIED` status.
- SLA calculations must compare `effectiveAt` against **valid verification** under clock quality standards, not against connector ACK.

### Distinguishing verification types

An HTTP 401 may indicate an expired token; when policy requires proving **revocation-before-expiry**, test with an unexpired token whose other conditions remain valid. HTTP 503 is not policy `DENY`. Blocking at a gateway does not cover background API paths bypassing the gateway.

## 26. Java: structured logging, MDC, and propagating correlation context

In Java apps, **SLF4J/structured JSON logging**, MDC, and OpenTelemetry can attach IDs to each request. **Never trust client-sent correlation headers as identities**; gateways or middleware must validate contexts and emit/split context appropriately.

### Middleware/pseudocode for HTTP requests

~~~java
// Illustrative pseudocode; framework/filter classes depend on system.
// Trace context should be handled by official instrumentation/tracers.
void handleRequest(HttpRequest request, HttpResponse response) {
    String correlationId = trustedCorrelationResolver.resolveOrCreate(request);
    String requestId = trustedRequestIdGenerator.newId();

    try {
        MDC.put("correlationId", correlationId);
        MDC.put("requestId", requestId);

        // Verified principal created by token/session authentication middleware.
        VerifiedPrincipal principal = securityContext.verifiedPrincipalOrNull();

        if (principal != null) {
            MDC.put("principalRef", principal.protectedRef());
            MDC.put("principalType", principal.type());
        }

        downstreamHandler.process(request, response);

        audit.emitStructured(
            "API_REQUEST_COMPLETED",
            correlationId,
            requestId,
            response.statusCode()
        );
    } finally {
        // Thread pools reuse threads: prevent leakage across requests.
        MDC.remove("principalRef");
        MDC.remove("principalType");
        MDC.remove("requestId");
        MDC.remove("correlationId");
    }
}
~~~

### Production requirements

1. **Never construct trusted principals from `X-User-Id`/`X-Role` headers**; rely solely on verified security contexts.
2. **MDC is typically thread-local**, failing to propagate automatically across reactive streams, `CompletableFuture`s, virtual threads, or queues; use framework-appropriate context propagation.
3. **Always clean up** on request end or exception so user A's logs never leak onto user B's thread-pool reuse.
4. **Client-supplied `correlationId`s** can be spoofed or collide; bound length/characters, namespace/trust them, and never use as permission proofs.
5. **Structured logs** must scrub secrets/PII and escape/encode inputs against log injection.
6. **Critical audit events** must emit via reliable delivery with retry/idempotency and integrity controls, never depending solely on debug loggers.
7. **Metrics labels** should avoid raw `principalId`/`correlationId` due to cardinality/privacy; store protected audit refs in dedicated audit stores.
8. **Never let log pipeline failures bypass authorization** on critical actions; handle per risk with clear buffering/failure policies.

### Trace context does not replace audit context

OpenTelemetry span contexts and MDC help diagnostic correlation; however, a Java app's **request state** differs from IGA's **business workflow state**. When enqueueing messages, preserve **`correlationId`/`causationId`/`operationId`** in the business envelope instead of expecting MDC to survive onto remote workers.

## 27. Java: propagation across message queues, idempotency, and event envelopes

A listener processing SCIM revokes must record a **stable operation ID** and **distinct attempt ID per execution**:

~~~java
record RevokeMessage(
    String messageId,
    String correlationId,
    String causationId,
    String operationId,
    String subjectRef,
    String targetAccountRef,
    String entitlementRef,
    long lifecycleRevision
) {}

void processRevokeMessage(RevokeMessage msg) {
    String attemptId = attemptIds.newId();

    try (CorrelationScope ignored = correlationScopes.open(
            msg.correlationId(), msg.operationId(), attemptId)) {

        if (!trustedMessageValidator.isAuthenticAndAuthorized(msg)) {
            audit.emit("REVOKE_MESSAGE_REJECTED",
                msg.operationId(), attemptId, "UNTRUSTED");
            return;
        }

        if (!currentLifecycle.isRevisionCurrent(
                msg.subjectRef(), msg.lifecycleRevision())) {
            audit.emit("REVOKE_MESSAGE_IGNORED",
                msg.operationId(), attemptId, "STALE_EVENT");
            return;
        }

        if (idempotencyStore.isAlreadyApplied(msg.operationId())) {
            audit.emit("REVOKE_DUPLICATE_ACKNOWLEDGED",
                msg.operationId(), attemptId, "NO_NEW_EFFECT");
            return;
        }

        ScimAck ack = connector.removeEntitlement(
            msg.targetAccountRef(), msg.entitlementRef());

        audit.emit("SCIM_REVOKE_ACKED",
            msg.operationId(), attemptId, ack.statusCategory());

        // Target readback and verification are a separate step.
        reconciliation.enqueueVerification(
            msg.operationId(), msg.targetAccountRef(),
            msg.entitlementRef());
    }
}
~~~

### Limitations of the pseudocode

- **Never record idempotency `COMPLETE` before reaching the defined verified state**, including when a target applies the call yet the connector times out.
- Require transactions/outboxes or equivalent reliability to **avoid losing events** between applying at targets and recording audits/verification.
- Enforce **event ordering** via revisions/sources of truth and guard against late re-grant events.
- **Do not rely on exact status strings** lacking target semantics; 204 is not equivalent to PEP `DENY`.
- If message metadata is untrusted, `correlationId` and `causationId` are diagnostic only and **must never elevate privileges**.
- With async executors/queues, establish and clean up MDC/OpenTelemetry context **per attempt**.

## 28. SIEM correlation logic: from rules to evidenced incidents

SIEM platforms use varied query languages (KQL, SPL, SQL, EQL, OTel queries, vendor DSLs). Rather than giving an easily misused vendor-specific query, the **algorithm** can be expressed step by step:

~~~text
INPUT:
  authoritativeLifecycleEvents
  verifiedIdentityLinks
  targetApiAuthorizationEvents
  requiredTargetInventory
  approvedExceptions

FOR EACH latest valid LEAVER event with effectiveAt:
    subjectKey = authority + tenant + stableSubjectId + lifecycleEpoch

    IF identity link missing/ambiguous:
        OPEN finding "UNVERIFIED_IDENTITY_MAPPING"
        CONTINUE

    FILTER target events:
        subjectKey matches by verified temporal mapping
        event.occurredAt >= effectiveAt - boundedClockUncertainty
        event.source is trusted
        event.type is recognized

    IF event.decision == ALLOW for prohibited action:
        OPEN incident candidate "RESIDUAL_ACCESS"
        ATTACH event evidence, scope and target

    FOR EACH required target and entitlement:
        CHECK validated revoke + readback + effective DENY evidence
        IF missing:
            MARK target UNVERIFIED
        IF stale ALLOW:
            MARK target REMEDIATION_REQUIRED

    COMPUTE verified coverage and SLA with clock quality
    DO NOT set overall VERIFIED until all required targets pass
~~~

### Points to distinguish

- **Event-time processing** may wait for late arrivals (watermarks) to curb false positives. Never delay **critical containment** merely waiting for every log to land.
- **Time-based correlations** must bound windows so an API call two years later after a rehire is never attached to an old incident.
- **Causal evidence** via `operationId`/approval/resource history beats mere matching subject and nearby timestamps.
- **Partial logging** must appear as a coverage gap; never treat missing events as zero occurrences.
- **Approved exceptions** require policy, owner, scope, and TTL; never auto-waive non-waivable SoD.
- **Alert aggregation** uses stable incident keys while retaining individual denied/allowed attempts, target nodes, and state transitions.

### Normalizing reason codes

Distinguish at least:
- **`INVALID_TOKEN`/`UNAUTHENTICATED`**.
- **`INSUFFICIENT_SCOPE`/`ROLE`**.
- **`SUBJECT_DISABLED`/`LEAVER`**.
- **`TENANT_MISMATCH`/`RESOURCE_DENIED`**.
- **`SOD_CONFLICT`**.
- **`PEP_UNAVAILABLE`/`INDETERMINATE`**.
- **`SYSTEM_ERROR`/`TIMEOUT`**.
- **`POLICY_ALLOW` and `BUSINESS_COMMITTED`** are two distinct outcomes.

An HTTP **503** or network fault must never be equated with **policy `DENY`**. An `ALLOW`ed request whose transaction rolls back likewise does not mean the business action succeeded.

## 29. Practice scenario: Mover retains access from an old token

### Context

Employee **Mai** moves from Payment Operations to Payment Control. Policy mandates the old Creator role be revoked before the new Approver role activates in the VN tenant. Authoritative HRIS sets Mover effective at **09:00**.

### Observed event chain

| Time | System | Event | Evidence/question |
| --- | --- | --- | --- |
| 08:55 | OAuth AS | `TOKEN_ISSUED` for Mai with Creator scope, `exp` 09:25. | `TokenRef`, issuer, Finance API audience. |
| 09:00 | HRIS | `HR_MOVER_EFFECTIVE` rev 32. | Stable subject and `effectiveAt`. |
| 09:00:10 | IGA | `ROLE_REVOKE_REQUESTED`. | `CausationId`=HR event, `operationId=op-creator-32`. |
| 09:01 | IdP | `GROUP_REMOVED`. | Canonical subject mapping and group version. |
| 09:02 | SCIM | `PATCH_ACK` 204. | Acknowledgment only. |
| 09:03 | ERP | `ROLE_READBACK_REMOVED`. | Do other direct roles/ACLs remain? |
| 09:04 | Finance API | `API_AUTHZ_ALLOW` `payment.create` with old token. | Residual access; check no-side-effect/transaction evidence. |
| 09:05 | IGA | `ACTIVATE_APPROVER_BLOCKED` due to SoD. | Blocked overlap per policy. |
| 09:07 | PEP | Current-state policy updated; `payment.create` `DENY`. | Verification event + healthy API. |
| 09:08 | IGA | `APPROVER_ACTIVATED` per approved scope. | Current-rights revalidation. |
| 09:09 | Finance API | Mai tries approving payment Mai created pre-Mover: `DENY`. | Transaction SoD inspects resource history. |

### How correlation explains the incident

1. **HR event** and operations share subject/business correlation, whereas each HTTP request has its own `requestId`/trace.
2. **ACK at 09:02** did not immediately strip access because tokens/sessions and PEP policies have separate lifecycles.
3. **`ALLOW` at 09:04** proves Creator access remained usable past `effectiveAt`, not a "login" bug.
4. **`DENY` at 09:07** confirms the residual window closed on the tested API path.
5. **Transaction SoD** at 09:09 still relies on payment `createdBy` even though Mai changed roles.
6. **Incident/SLA** must log detection, remediation, and `verifiedAt`; never claim 09:02 as effective revocation time.

### Outcome

Within the Finance API test scope, evidenced revocation latency from 09:00 to 09:07 is **7 minutes**; **system-wide** completion holds only once all other required targets carry matching verification. If policy limits latency to 5 minutes, this is an **SLA breach** even though the state was remediated.

## 30. Practice scenario: Leaver with SaaS PAT and unmapped account

### Context

Employee **An** leaves at **17:00**. IGA disables the IdP account, revokes refresh grants, and sends SCIM updates to CRM and Finance SaaS. A legacy integration still uses a **personal access token (PAT)**.

### Initial investigation

~~~text
17:00  HR_LEAVER_EFFECTIVE(subject=person-330)
17:01  IDP_ACCOUNT_DISABLED(subject=idp-119)
17:02  OAUTH_REFRESH_GRANT_REVOKED(subject=idp-119)
17:04  SCIM_USER_DISABLED(target=crm-user-870)
17:06  SCIM_USER_DISABLED(target=finance-user-201)
17:10  SAAS_API_AUTHZ_ALLOW(action=reports.export,
       targetAccount=legacy-saas-user-77)
~~~

Without a **verified temporal link** between `legacy-saas-user-77` and `person-330`, the engine must not blame An based on matching email/display name. It opens `UNVERIFIED_IDENTITY_MAPPING` and investigates provisioning/account records. Once linked and API `ALLOW` confirmed, this becomes **residual access**.

### Follow-up after verification

- Compare **issuer + stable subject**, target account IDs, and historical account linking.
- Check whether local PATs revoke alongside SCIM disablement; if not, revoke the PAT at target.
- Inspect whether `reports.export` exported actual data or only got `ALLOW`.
- Inspect active app-local ACLs and issued token sessions.
- Remove former owner's access on vaults/CI-CD if An controlled service credentials.
- Run a safe negative probe post-revocation plus a positive control on the live endpoint.
- Retain An's full permission audit while protecting privacy, never quoting the raw PAT.

### Trustworthy outcome

Only upon verifying mapping, target readback, and **API `DENY`** is evidence complete for the PAT path. If the 17:10 access event hits SIEM at 17:30, use **`occurredAt`**—not ingestion time—to measure the residual access window.

## 31. Practice scenario: service account acting on behalf of a user and SoD

### Context

Service principal **`finance-approval-bot`** calls the Payment API to execute workflows approved by controllers. The bot holds a **technical identity**, while the request came from a human approver.

### Risk of logs with client ID only

~~~text
API_AUTHZ_ALLOW
  technicalActor = finance-approval-bot
  action = payment.approve
  resource = payment-700
~~~

This log cannot tell **who requested approval**. If the payment creator also triggered the bot, comparing only `technicalActor` against `createdBy` misses self-approval.

### Better event model

~~~json
{
  "eventType": "PAYMENT_APPROVAL_ATTEMPT",
  "correlationId": "corr-payment-700",
  "operationId": "approve-payment-700-v2",
  "technicalActor": {
    "principalType": "WORKLOAD",
    "principalRef": "finance-approval-bot"
  },
  "initiatingHuman": {
    "principalType": "HUMAN",
    "principalRef": "person-411",
    "contextTrust": "VERIFIED_DELEGATION"
  },
  "resourceRef": "payment-700",
  "resourceCreatedBy": "person-411",
  "ruleVersion": "SOD-SELF-APPROVAL-v3",
  "decision": "DENY",
  "reasonCode": "SAME_BUSINESS_ACTOR",
  "businessEffectsCommitted": false
}
~~~

### Mandatory rules

- Human initiators must come from **verified delegation contexts**, never self-asserted headers.
- If the bot runs on a schedule, **never invent a human initiator**; log the real business trigger/approval reference.
- If the bot holds broad app-only rights, authorization must still check **approval chains and resource history** when maker–checker applies.
- Two service accounts are not automatically two independent controls; check **who can edit pipelines, read secrets, or assume both**.
- Log correlation aids investigation, yet **the PEP must block** conflicts before payment approval commits.

## 32. Practice scenario: dropped logs, replays, and delayed events

### Context

IGA emits Mover revoke revision 56; the connector errors and retries three times. Meanwhile, HRIS sends Leaver revision 57. After an outage, a queue replica replays Mover revision 56.

~~~text
12:00  HRIS MOVER revision=56
12:01  IGA REVOKE op=revoke-56, attempt=1 -> timeout
12:02  IGA REVOKE op=revoke-56, attempt=2 -> 429
12:03  HRIS LEAVER revision=57
12:04  IdP disabled, Finance API current-state DENY
12:05  Old MOVER revision=56 replayed
12:05  Consumer IGNORED_STALE_EVENT revision=56
12:06  Reconciliation verifies required targets
~~~

### Questions to resolve

1. Can every attempt trace back to **one `operationId`**?
2. Are distinct **`attemptId`s** preserved to explain timeout/429?
3. Is ordering verified by **source revision** rather than timestamps alone?
4. Does an **`IGNORED_STALE_EVENT`** log prove no re-grant occurred?
5. Are DLQ/backlog metrics and alerts firing when logs/ACKs drop?
6. If a revoked action still returns `ALLOW` on a target after 12:03, is separate evidence logged?
7. Do positive controls distinguish target outages from real `DENY`s?
8. Did replay mutate state or only emit duplicate telemetry? Are idempotency and reconciliation sound?

Seeing only multiple `PATCH_SENT` lines risks miscounting three separate revocations. Keeping only the latest event and wiping retry history leaves operators unable to explain latency or why the target was partial.

## 33. IAM log correlation test matrix

Tests must use **synthetic events, test principals, trusted test timestamps, approved resource probes**, and an **independent test oracle** derived from policies/schemas. Never use real production tokens, sessions, or accounts in fixtures without authorization.

| ID | Case | Expected outcome |
| --- | --- | --- |
| LC01 | Gateway generates valid `correlationId` for HTTP request. | All logs for the request share the correlation context. |
| LC02 | Internet request injects `traceparent` matching an admin trace. | Never infers admin actor/rights from `traceparent`. |
| LC03 | Correlation header contains newline/log injection. | Bounded, sanitized, or regenerated; structured log intact. |
| LC04 | Oversized `correlationId` header. | Rejected/normalized per policy; log size bounded. |
| LC05 | Two independent requests for same subject within one minute. | Not merged into one business operation without a link. |
| LC06 | Lifecycle workflow fans out to three targets. | All three operations link accurately to parent event. |
| LC07 | One revoke operation retries three times. | One logical operation, three `attemptId`s. |
| LC08 | Duplicate delivery of same `eventId`. | Message deduplicated, audit attempts kept, no double grant. |
| LC09 | SCIM connector times out yet target applied revoke. | Reconciliation reads back without false timeout conclusion. |
| LC10 | SCIM PATCH 204 yet target role remains. | Not `VERIFIED`; mismatch flagged. |
| LC11 | IdP group removed yet app-local ACL still ALLOWS. | Residual access finding and target remediation. |
| LC12 | HRIS Joiner pre-provisioned before `effectiveAt`. | No violation if policy permits early provisioning; checks actual pre-start access. |
| LC13 | Joiner account active before business `effectiveAt` against policy. | Early access detected with evidence. |
| LC14 | Mover uses old token `ALLOW`ed by API after revoke. | Links `tokenRef`/subject to JML and reports stale authorization window. |
| LC15 | Mover gets new role before old revoked; SoD forbids overlap. | Conflict detected via effective rights. |
| LC16 | Mover self-approves payment created before role change. | SoD correlation leverages resource actor history. |
| LC17 | Leaver shows `API_AUTHZ_ALLOW` past `effectiveAt`. | Residual access candidate with full target/source context. |
| LC18 | Leaver shows only `AUTHZ_DENY` past `effectiveAt`. | Does not conclude a successful breach from deny alone. |
| LC19 | API returns 503 during verification. | `UNVERIFIED`; not counted as verified `DENY`. |
| LC20 | API returns 403 yet async worker wrote export file. | Unauthorized side effect caught via transaction/audit logs. |
| LC21 | SSO logout succeeds yet JWT/API still ALLOWS. | Separates session logout from token lifecycle. |
| LC22 | OAuth refresh token revoked while access JWT remains unexpired. | Does not report all-tokens revoked while RS still ALLOWS. |
| LC23 | SaaS PAT still works after SCIM disable. | Detects credentials outside OAuth/SCIM. |
| LC24 | IdP user shares email with different immutable subject on rehire. | Never merges principals across eras. |
| LC25 | User changes email alias. | Stable subject mapping preserves event linkage. |
| LC26 | Two users share one NAT IP. | Never merges identities by IP. |
| LC27 | OIDC pairwise `sub` differs across two clients. | Linked only via verified authoritative mapping. |
| LC28 | SAML transient NameID changes per session. | Transient ID never treated as stable identity. |
| LC29 | SCIM target account IDs numerically collide across two tenants. | Joins enforce target namespace/tenant; no cross-tenant mix. |
| LC30 | App-only service principal calls API without human initiator. | Actor is workload; never invents owner as initiator. |
| LC31 | Service acts OBO with verified user context. | Records both technical actor and human initiator under valid authority. |
| LC32 | Client sends `X-User-Id` differing from authenticated actor. | Unverified header ignored for event attribution. |
| LC33 | Two differently named service accounts controlled by one operator. | SoD review evaluates actual controller/trust graph. |
| LC34 | OAuth `tokenRef`/`jti` absent in API log. | Correlates via other protected refs or flags coverage limit. |
| LC35 | Raw JWT logged in structured logs. | Privacy/security regression FAILS; redaction and incident handled. |
| LC36 | Password reset token or MFA seed appears in trace. | FAILS; data scrubbed and exposure assessed. |
| LC37 | Trace sampling drops a critical transaction's request. | Audit events remain complete via independent pipeline. |
| LC38 | Queue message runs on another worker losing MDC. | Context propagation verified; never tags previous thread's subject. |
| LC39 | Java thread pool reuses thread with stale MDC. | `finally`/cleanup prevents user A logs tagging user B. |
| LC40 | Out-of-order stale Mover revision arrives after Leaver. | Stale event ignored, audited with reason, no re-grant. |
| LC41 | Producer clock skewed by 4 minutes. | Uncertainty flagged; ordering never relies on raw timestamps alone. |
| LC42 | Event ingested 30 minutes after `occurredAt`. | Timeline built from `occurredAt`/causation; ingestion lag measured separately. |
| LC43 | Events share `correlationId` across invalid source/trust domains. | Not treated as trusted business chain without proof. |
| LC44 | Business operation spans three days and 10 traces. | Joined via business correlation/causation, not forced into one `traceId`. |
| LC45 | One API trace contains many spans. | `spanId` separated from business `operationId`. |
| LC46 | Query joins solely on subject, ignoring tenant/validity. | Regression catches false join and enforces scoped keys. |
| LC47 | Target account reassigned to another person next day. | Temporal identity link respects `validFrom`/`validTo`. |
| LC48 | Forged audit event arrives from untrusted source. | Ingestion provenance check rejects or marks `UNTRUSTED`. |
| LC49 | Schema v2 adds field with altered meaning. | Version-aware normalization avoids silent mis-mapping. |
| LC50 | Collector downtime drops logs at one RS. | Coverage gap/backlog alert; never infers zero violations. |
| LC51 | High throughput causes logger to drop audit events. | Detects data loss; triggers retries/buffering/incident per risk. |
| LC52 | Tenant A SIEM analyst queries tenant B data. | Tenant isolation/RBAC blocks access. |
| LC53 | Audit config editor tries deleting their own logs. | SoD/tamper-evidence controls and separate audit event. |
| LC54 | Broker replays event with same `messageId`. | Dedup/attempt modeling avoids writing two business outcomes. |
| LC55 | Two concurrent approvals on same payment. | Correlates transaction version, actor/history, commit outcome. |
| LC56 | Approval request carries `approvalId` yet lacks beneficiary. | `UNVERIFIED_MAPPING`, never assigns approver to arbitrary person. |
| LC57 | Resource Server policy `DENY` yet gateway returns `ALLOW`. | Detects PDP-vs-PEP mismatch and zero side effects. |
| LC58 | Token issued after `APP_DECOMMISSIONED`. | Trust/issuer residual finding; target authorization verified. |
| LC59 | Correlation HMAC key rotation breaks historical joins. | Controlled key version/rotation preserves valid evidence. |
| LC60 | Redaction differs between raw logs and SIEM dashboards. | Security review confirms raw storage also lacks tokens/secrets. |
| LC61 | Verification hits one API node while another stale-cached node `ALLOW`s. | Not `VERIFIED` across full required RS coverage. |
| LC62 | Approved exception past TTL still suppressed by detector. | Enforces exception expiry; creates new finding. |
| LC63 | Audit logs `AUTHZ_ALLOW` yet business transaction rolled back. | Does not report payment succeeded without committed event. |
| LC64 | Payment commits yet response times out before client. | Business outcome relies on ledger/transaction, not response alone. |
| LC65 | Access review `KEEP` yet target role removed out-of-band. | Flags desired-vs-actual drift without unapproved re-granting. |
| LC66 | SCIM bulk batch fails 1 of 100 items. | Separates per-item outcomes and remediates failed item. |
| LC67 | Legacy account lacks authoritative identity mapping. | Records `UNVERIFIED`; never auto-deletes from statistics. |
| LC68 | Resource probe returns `DENY` because test account lacked fixture data. | Test oracle checks exact reason and positive control. |
| LC69 | User still permitted to read reports post-Mover, yet correlation rule flags every action. | Eliminates false alarms; scopes rule to revoked entitlements. |
| LC70 | SOAR automation disables another principal based on correlation candidate. | Requires authority, confidence/evidence, and safeguards; never auto-acts on heuristic joins. |

### Test stratification

| Layer | What must be proven |
| --- | --- |
| **Schema/normalization** | Event types, versions, mandatory fields, redaction, unknown handling. |
| **Identity linking** | Stable IDs, tenant/issuer namespaces, temporal mappings, rehires, aliases. |
| **Causality/trace** | `CorrelationId`/`causationId`, W3C trace context, queue fan-out, retries. |
| **JML end-to-end** | Joiner activation, Mover overlap, Leaver revocation, session/token residuals. |
| **Authorization** | RBAC/ABAC, SoD, trusted actors, effective PEP, and side effects. |
| **Fault tolerance** | Out-of-order, duplicates, dropped events, clock skew, SIEM outages. |
| **Privacy/integrity** | Zero secrets in logs, provenance, tenant access, tamper evidence. |
| **Operational reporting** | Coverage gaps, accurate SLA timestamps, reason-coded alerts. |

### PASS requires both positive and negative checks

For example, post-Leaver, an API returns `DENY` for an old token **because the API is down**: cannot report `SUCCESS`. A positive control must prove the target is healthy, then a negative probe proves policy blocks the specific principal/action. For write operations, confirm **zero unauthorized side effects**.

## 34. KPIs and dashboards for log correlation

| KPI | Definition | How to avoid mismeasurement |
| --- | --- | --- |
| **Event schema coverage** | % of producers emitting valid `eventType`/version/mandatory fields. | Never count "has text logs" as schema coverage. |
| **Correlation link completeness** | % of workflows holding required events and valid causation refs. | Having a `correlationId` does not guarantee complete steps. |
| **Identity link verification rate** | % of target accounts with verified canonical mappings. | Never count email-only links as verified. |
| **Required-target visibility** | Mandatory targets/PEPs with telemetry and readback/probes. | Missing targets do not equal zero incidents. |
| **Ingestion delay P95/P99** | `observedAt - occurredAt` on sources with trusted clocks. | Note clock uncertainty and heavy-tailed late events. |
| **Orphan event rate** | Events lacking parent/business correlation where expected. | Standalone events should not be forced to carry parents. |
| **Duplicate/attempt ratio** | Delivery duplicates vs. retries by `operationId`/`attemptId`. | Do not collapse genuine retries into duplicates. |
| **Revocation verified latency** | `verifiedAt - effectiveAt` across required targets. | Never use connector ACK or SIEM ingestion timestamps. |
| **Residual access detections** | Verified API `ALLOW`s past revoke `effectiveAt` outside exceptions. | Correlation candidates are not always confirmed violations. |
| **Policy-enforcement gap** | PDP `DENY` yet PEP/transaction still executes. | Verify business side effects, not HTTP status alone. |
| **SLA compliance by risk tier** | Final target completes before policy deadline. | Never drop an unverified High-risk target from the denominator. |
| **Log-integrity failures** | Missing/broken sequences, tampering, invalid provenance. | Separate dropped logs from malicious deletion. |
| **Secret exposure in telemetry** | Raw tokens/keys/passwords caught via safe controls. | Never inject real secrets into SIEM just to test detection. |
| **False-positive/false-negative findings** | Detections needing tuning per audit reviews and missed incidents. | Never suppress alerts to the point of losing sensitivity. |
| **Mean time to investigate** | From alert to confirmed causal chain/evidence. | Measure only on cases with adequate data quality. |

### Handy formulas

**Revocation latency per required target**:

\[
L_t = \operatorname{verifiedAt}_t - \operatorname{effectiveAt}
\]

**Whole workflow** (only when every required target holds verified evidence):

\[
L_{\text{workflow}} = \max_t(\operatorname{verifiedAt}_t)-\operatorname{effectiveAt}
\]

**Verified coverage**:

\[
C = \frac{\#\text{required targets verified}}{\#\text{required targets in scope}} \times 100\%
\]

If 4/5 targets hold evidence, **coverage = 80%**; the overall workflow cannot report verified. The denominator must come from the **approved target inventory**, never from targets that happened to emit logs—otherwise silent targets vanish from statistics.

### Useful dashboards

A dashboard should enable drilling from a **lifecycle event** to these nodes:
- Subject and verified target account mappings.
- Access requests/approvals and entitlement deltas.
- IdP/SCIM operations + retries.
- Session/token actions where trusted metadata exists.
- API/PEP decisions by tenant/resource.
- Negative probes and no-side-effect evidence.
- Active exceptions/suppressions.
- Target statuses: `VERIFIED`, `PARTIAL`, `UNVERIFIED`, `REMEDIATION`.
- Outstanding owners, SLA deadlines, and log coverage gaps.

Do not expose emails, full IPs, or raw payloads to every dashboard viewer. Separate **analyst views, auditor views, and privileged evidence views** by role.

## 35. Troubleshooting: when log correlation breaks or misleads

### Case A — HRIS has the event, IGA lacks `correlationId`

**Symptom:** HRIS emitted `ROLE_CHANGED`, yet no corresponding workflow exists in IGA.

**Checks:**

1. Did the source event carry `messageId`/`eventId` and reach the collector?
2. Did the webhook/API gateway generate `correlationId`/`causationId` and log the boundary event?
3. Is the queue holding **retries/DLQ/backlog**, or did the schema validator drop it?
4. Is the canonical subject identity mapping valid without cross-tenant collision?
5. Was the event's revision **older than current state** and legitimately skipped?
6. If policy blocked workflow creation, is there a reason-coded rejection?

**Do not jump to conclusions:** "HR event lost" simply because SIEM lacks IGA logs. It could be blocked as a **stale revision**, unauthorized, dropped in telemetry, or delayed by clock/ingestion lag.

### Case B — Two people merged into one trail

**Symptom:** Dashboard shows user A performing user B's actions.

**Common root causes:**
- Joined by email/username after a rename or rehire.
- Ignored issuer/tenant when matching `sub` or token `jti`.
- Trusted an unauthenticated `X-User-Id` request header.
- Uncleaned MDC in a Java thread pool.
- Used NAT IP or client-supplied `traceparent` as identity proof.
- Applied current mappings backward onto historical logs outside valid intervals.

**Fix:** temporarily flag `UNVERIFIED_IDENTITY_MAPPING`, verify authoritative mapping sources and intervals, fix the pipeline, and assess impact on previously closed incidents.

### Case C — Connector succeeded yet API still `ALLOW`s

**Symptom:** SCIM 204, target readback matches, yet policy API permits the old action.

**Investigate:**
- Stale JWT claims/refresh tokens, SP sessions, or local PATs.
- Unremoved app-local ACLs, role inheritance, or nested groups.
- Stale PDP/PEP cache, delayed policy events, or an unsynced RS node.
- Bulk/async endpoints bypassing authorization middleware.
- Wrong target account mapping revoking the wrong account.
- Readback checked groups while permissions came from a separate direct entitlement.
- Backend logged `ALLOW`—did the transaction actually commit?

**Fix:** open **residual access/remediation**, block the action per policy, and **verify `DENY`** at required PEPs. Never just retry SCIM PATCH expecting another 200.

### Case D — SIEM has a data gap

**Symptom:** Collector dropped events, traces are missing, or a target lacks onboarded logs.

**Handling:** inspect producer health logs, buffers/retries, consumer lag, drop counters, and storage ACLs/retention. Explicitly document **the missing data interval**, unobserved systems, and alternative proof via **target readbacks/probes**. Never claim zero violations during a gap.

### Case E — Alert spike after deploying a new policy

**Symptom:** Thousands of `AUTHZ_DENY` events after rollout.

**Categorize:**
- Token/JWKS/issuer/audience validation drift.
- Wrong role mapping or overly broad policy.
- Client refresh loops, bad consent, or wrong-tenant token caches.
- Resource Server failed to load current state.
- Genuine unauthorized access properly blocked.

**Workflow:** use **positive controls** to spot false denies, compare deployed policy versions/target nodes, inspect reason codes, and perform **controlled rollbacks** when approved. Never disable all checks just to clear red dashboards.

## 36. Common mistakes in IAM log correlation

| Mistake | Consequence | How to fix |
| --- | --- | --- |
| Requiring only a `correlationId` field in logs. | ID exists without source, causal chain, or outcomes. | Correlation + causation + business operation + clear status. |
| Using `traceId` as user ID. | Mixes people, trust boundaries spoofed. | Trusted principal from auth middleware. |
| Trusting client-supplied `traceparent`/`X-User-Id`. | Log spoofing and identity substitution. | Gateway/tracer trust contexts + canonical principals. |
| Joining on email or IP. | Alias changes/NAT/rehires cause false attribution. | Immutable subjects + issuer/tenant and temporal links. |
| Using bare IdP subject across multiple issuers. | ID collisions and cross-tenant joins. | Composite scoped principal keys. |
| Conflating `requestId` and `operationId`. | Retries counted as new operations or attempts lost. | Stable business operation + distinct attempt IDs. |
| Sharing one trace across a multi-day campaign. | Bloated traces losing semantics. | Business correlation, span links, multiple traces. |
| Sorting timelines solely by ingestion time. | Queue delays invert business event order. | `occurredAt`, `observedAt`, revisions/causation. |
| Ignoring clock drift. | Corrupted SLAs and causal ordering. | Clock quality metadata/uncertainty. |
| Counting SCIM ACK as `VERIFIED` revocation. | Tokens/local grants still `ALLOW`. | Target readback + PEP negative evidence. |
| Treating IdP logout as blocking all access tokens. | JWTs/refresh/local sessions stay alive. | Separate session/token lifecycles and RS outcomes. |
| Treating all events for one subject as one workflow. | Merges unrelated independent requests. | Add operation/resource/time/authority bounds. |
| Interpreting missing logs as zero activity. | Masks visibility gaps. | Required source inventory, `UNVERIFIED` metrics. |
| Checking only HTTP 401/403. | Gateway blocked for another reason; async side effects persist. | Reason codes, positive controls, transaction outcomes. |
| Checking only PDP decisions, ignoring PEP enforcement. | Policy works yet endpoints bypass it. | API/worker verification, no-side-effect checks. |
| Treating service owner as human initiator. | Wrong accountability, bypasses SoD. | Separate actor/initiator/owner fields. |
| Omitting policy/role versions. | Cannot reconstruct why decisions happened. | Versioned policy and entitlement catalogs. |
| Ignoring rehires. | Old grants wrongly bound to returning staff. | Time-valid identity links and lifecycle epochs. |
| Missing `eventId`/idempotency. | Broker replays inflate revoke counts and alerts. | Stable event IDs + per-attempt metadata. |
| Logging raw access tokens for easy joins. | SIEM becomes a credential cache, replay risk. | Protected `tokenRef` or metadata, no raw values. |
| Plain SHA-hashing emails and calling them anonymous. | Vulnerable to dictionary brute-force; still personal data. | Keyed pseudonymization + access/retention. |
| Redacting in dashboards while keeping raw secrets in storage. | Still leaks via raw SIEM exports. | Pipeline-level redaction and source protection. |
| Leaving log producers unauthenticated. | Attackers inject fake events misleading analysts. | Provenance, authenticated transport, schema validation. |
| Sampling audit events like debug traces. | Drops primary evidence of access changes. | Dedicated audit pipeline with reliability controls. |
| Letting prod developers delete their own audits. | Enables concealing abuse. | SoD, RBAC, tamper-evident retention. |
| Computing KPI denominators from log-emitting targets. | Missing targets vanish from coverage. | Approved required-target inventory as denominator. |
| Shortening `ACCESS_REVOKE_REQUESTED` to `ACCESS_REVOKED`. | Overstates evidence state falsely. | State taxonomy: requested/applied/verified. |
| Auto-disabling users from timestamp-proximate correlation candidates. | May lock the wrong principal. | Require authority, link confidence, safeguards, approvals. |
| Turning off detections when false positives rise. | Loses real threat detection. | Tune mappings, suppression/thresholds per policy. |

**Correlation quality equals the product of identity source quality, event semantics, provenance, time accuracy, and coverage.** A pretty dashboard cannot fix fundamental flaws if targets omit action logs or fail to enforce access checks at APIs.

## 37. IAM log correlation implementation checklist

1. **Clear objectives:** define which JML, access review, security detection, incident, or SLA needs are served.
2. **Source catalog:** HRIS, IGA, IdP, SSO, SCIM, OAuth AS, apps, API/PEPs, PAM, service identities, and audits.
3. **Owner per source:** accountable for schema, availability, identity mapping, and retention.
4. **Event taxonomy:** clearly distinguish `AUTHN`, `AUTHZ`, `GRANT`, `REVOKE`, `APPROVAL`, `PROVISION`, `VERIFICATION`, `INCIDENT`.
5. **Schema versions:** every producer has versions and mandatory fields; unknown events never map blindly.
6. **Event envelopes:** `eventId`, `eventSource`, `occurredAt`, `observedAt`, `eventType`, `outcome`.
7. **Business correlation:** `correlationId` binds workflows; `causationId`/`parentEventId` preserve real links.
8. **Technical traces:** W3C `traceparent`/`tracestate` or matching tracing contract; never trust client context for auth.
9. **Async tracing:** queue retries, fan-out, attempts, DLQs, and manual interventions keep causal links.
10. **Stable identity:** canonical subject with source authority and tenant; verified time-valid mappings to target accounts.
11. **Rehires/aliases:** never join solely on email or apply current mappings retroactively across all history.
12. **Human/workload separation:** actor, initiator, beneficiary, approver, executor, verifier, and owner kept distinct.
13. **Entitlement context:** role/permission IDs, targets, scopes, policy versions, desired vs. actual state.
14. **Token/session context:** issuer, protected token references, `clientId`, `sessionRef`, audience when needed; never raw values.
15. **Timestamps:** `effectiveAt`, `appliedAt`, `verifiedAt` distinct; UTC/clock quality/late events handled.
16. **Joiner tests:** pre-provisioning, start-date activation, and API `ALLOW`/`DENY` at exact boundaries.
17. **Mover tests:** old/new roles, residual JWT/session/local ACLs, SoD, revoke-before-grant where applicable.
18. **Leaver tests:** IdP disable, SCIM, tokens/RT/PATs, app-local access, and verified `DENY`.
19. **Target readbacks:** connector ACKs never automatically become completion evidence.
20. **PEP coverage:** APIs, bulk endpoints, exports, async workers, databases, and local SaaS have no bypasses.
21. **No unauthorized effects:** verify business commits and side effects whenever policy returns `DENY`.
22. **Verified evidence:** positive controls, negative probes, reason codes, observed outcomes, target IDs/`verifiedAt`.
23. **Provenance:** producer authentication, schema validation, trusted enrichment, and injection protection.
24. **Privacy:** data minimization, zero secrets, protected refs, tenant isolation, and retention.
25. **Integrity:** SIEM access reviews, audit logs for reading/deleting evidence, tamper-evident storage.
26. **Resilience:** network drops, retries, duplicates, DLQs, collector outages, backlogs, and dropped-event alerts.
27. **Event ordering:** revisions/idempotency; delayed events cannot re-grant after Leaver.
28. **Policy governance:** correlation rule versions/owners, independent reviews, exception TTLs, rollbacks.
29. **Operational KPIs:** correlation completeness, mapping coverage, clock skew, lag, verified latency, `UNVERIFIED` targets.
30. **Alert triage:** distinguish actual violations, denied attempts, potential conflicts, missing data, and outages.
31. **Incident handoffs:** `incidentId`/`correlationId`, `evidenceRefs`, target owners, severities, remediation steps.
32. **Evidence completeness:** missing critical targets yield `PARTIAL`/`UNVERIFIED`, never `PASS`.
33. **Regression coverage:** automated tests for identity/links/causality/time/privacy/authorization after IdP/SCIM/role schema changes.
34. **Periodic reviews:** update target inventories and detections for new apps, token flows, and workloads.

## 38. Self-check questions and answers

**Q1.** What is the purpose of log correlation in IAM, and why are IdP logs alone insufficient?

**Answer:** It links events across HRIS, IGA, IdP/SSO, SCIM, applications, and APIs to reconstruct **who/which request changed which permissions, when, and with what effective outcome**. IdP logs can prove logins or group updates, yet cannot verify downstream APIs actually `DENY` old permissions.

**Q2.** How does `correlationId` differ from `traceId`?

**Answer:** `CorrelationId` by design can span **multi-day business workflows**; `traceId` usually tracks a single **technical execution trace** of spans. One workflow can span many traces, and `traceId` is not a stable user ID.

**Q3.** When are `causationId`/`parentEventId` needed?

**Answer:** Whenever you must explain **which event/operation caused** another event, especially across queue fan-outs, retries, and JML. Sharing subject and timestamp alone does not prove causality.

**Q4.** Why not use email as the sole join key?

**Answer:** Emails change, have aliases, or get recycled on rehires. Use **issuer/authority + immutable subject + tenant**, mapped to target accounts with provenance and `validFrom`/`validTo`.

**Q5.** Can a client-supplied `traceparent` prove a user authenticated?

**Answer:** No. `Traceparent` is tracing context, not proof of principal identity or rights. Actors must come from **verified authentication contexts**, and gateways must sanitize untrusted trace headers.

**Q6.** Why does SCIM PATCH returning 204 not prove access was revoked?

**Answer:** An ACK shows request processing per contract, saying nothing about target-local ACLs, sessions, JWTs, or PATs. Readback and **effective authorization proof** at required PEPs are needed.

**Q7.** When a connector retries an operation three times, how many operation IDs and attempt IDs should exist?

**Answer:** One **`operationId`** for the logical operation and three distinct **`attemptId`s** (by convention), preventing triple-counting business operations while retaining retry history.

**Q8.** How do `occurredAt` and `observedAt` differ?

**Answer:** `occurredAt` is when the producer states the event happened; `observedAt` is when the collector received it. Ingest lag does not shift business `effectiveAt`; preserve both alongside clock quality to build accurate timelines.

**Q9.** When HRIS sends Mover at 09:00 and an API `ALLOW`s old permissions at 09:04, what can be concluded?

**Answer:** Provided subject mapping, trust, and timestamps are reliable, that is a **residual access event/candidate** past effective revocation. Check the exact action/target, business outcome, exceptions, and coverage to determine precise impact.

**Q10.** Why can a user without the Creator role still be barred from approving an old payment?

**Answer:** Transaction-level SoD relies on **resource actor history**; the payment's `createdBy` still points to that user. Correlation must join the current actor with historical creators, not merely current roles.

**Q11.** A batch service principal calls an API. Should the owner team be logged as the actor performing the action?

**Answer:** No. Log the **technical actor** as the service principal, **owner/sponsor** as the accountable party, and **human initiator** only when trusted verified delegation context exists.

**Q12.** An API returns 503 when testing a Leaver's old token. What is the verification status?

**Answer:** `UNVERIFIED` due to an availability error, not authorization `DENY`. Require a positive control and negative probe proving access is genuinely denied by a healthy API.

**Q13.** Why can't an `AUTHZ_ALLOW` log alone confirm a payment transferred funds?

**Answer:** Authorization `ALLOW` is the decision permitting the request, whereas the business transaction may roll back, time out, or fail to commit. Correlate with the **transaction ledger/`COMMITTED` event** and side effects.

**Q14.** A user has two different OIDC pairwise subjects. Does that prove two different people?

**Answer:** No. Obtain authoritative mappings from IdP/IGA matching issuer/client/sector contracts; never guess from patterns or emails.

**Q15.** Why cannot correlation logs replace the source of truth to grant/revoke rights?

**Answer:** Event stores experience **ingestion delays, event drops, stale states, or enrichment errors**. Authorization and provisioning need current authoritative states and policy gates; SIEM serves monitoring, investigation, and reconciliation.

**Q16.** A `LEAVER` event processed before a delayed old `MOVER` arrives. What does the system need?

**Answer:** **Lifecycle revisions, current-state checks, and idempotency** to block stale events from re-granting permissions. Logs must record the stale event was ignored due to stale revision.

**Q17.** When should HMAC be used for correlation refs instead of plain hashes?

**Answer:** When joining sensitive identifiers across systems without storing raw identifiers, keyed HMAC with protected keys mitigates dictionary-guessing risks of plain hashes. Data remains linkable, however, requiring key/retention/access governance.

**Q18.** Why cannot distributed tracing replace audit logging?

**Answer:** Traces can be **sampled**, drop across async boundaries, and lack audit-grade integrity and retention protection. Access changes and business transactions need dedicated audit events with provenance.

**Q19.** Which timestamps are needed to measure revocation SLAs accurately?

**Answer:** At minimum `effectiveAt` (policy cutoff), `appliedAt` (change executed), and `verifiedAt` (PEP `DENY` evidence), plus clock quality, target coverage, and SLA deadlines.

**Q20.** If four of five targets have verified deny, can the system safely report Leaver completed?

**Answer:** No. Coverage is only 80%; the fifth target must remain `UNVERIFIED`/`PARTIAL` or `REMEDIATION` per evidence. The denominator comes from the required-target inventory, not only log-emitting sources.

**Q21.** How do you rule out false positives on an "API_ALLOW after Leaver" alert?

**Answer:** Check canonical subject mapping and temporal validity, source provenance, event-time/clock skew, exact action/resource, approved exceptions, policy version, and transaction outcome. Never conclude solely from matching email or nearby timestamps.

**Q22.** Why do correlation rules need versions and independent test oracles?

**Answer:** Because mapping/schema/policy shifts can cause rules to mis-join or miss events. Test expectations must derive from **approved business/IAM rules** and synthetic fixtures with known outcomes, never by copying the tested rule's own logic.

**Q23.** For a decommissioned service account still receiving token issuances, what must be investigated?

**Answer:** Active trust bindings, client credentials/refresh grants, role scopes, runtime sources, AS issuers, token audiences, API acceptance, and ownership. Do not simply delete the app registration and ignore lingering tokens.

**Q24.** What is the best indicator that log correlation reduces residual access?

**Answer:** It links **JML effective event → actual target grant/session/token state → verified API `DENY`** with clear coverage and timestamps, while surfacing remaining `ALLOW` paths for remediation. Simply counting logs carrying a `correlationId` is not enough.

## 39. Reference material and items to verify against real systems

| Topic | Related standards/ecosystems | What to verify in practice |
| --- | --- | --- |
| **Distributed tracing** | W3C Trace Context; OpenTelemetry specifications, semantic conventions, context propagation. | Trace header/baggage handling at trust boundaries, sampling, span links. |
| **Identity provisioning** | SCIM Core Schema/Protocol: RFC 7643, RFC 7644. | User/group IDs, `externalId` semantics, PATCH/bulk/readback, app-local grants. |
| **OAuth/OIDC** | OAuth 2.0 and access token/introspection/revocation specs; OpenID Connect Core. | Issuer+subject, session/token/grant lifecycles, audience, provider logging. |
| **SAML federation** | SAML 2.0 Core/Profiles and IdP contracts. | NameID formats, SP mappings, attribute minimization. |
| **Security logging** | NIST SP 800-92; OWASP Logging Cheat Sheet. | Schemas, clock quality, log injection, redaction, incident response. |
| **Audit controls** | NIST SP 800-53 Audit and Accountability family or organizational control frameworks. | Evidence provenance, access controls, retention, tamper resistance, SoD. |
| **Time format** | RFC 3339 / ISO 8601 and clock synchronization practices. | `occurredAt`, `ingestedAt`, `effectiveAt`/`verifiedAt`, and drift. |
| **SIEM/SOAR** | Documentation of the deployed SIEM/stream processor. | Join semantics, event-time windows, duplicate delivery, RBAC/tenant isolation. |
| **IAM lifecycle** | Internal HRIS/IGA/IdP/SCIM/PAM workflows and RBAC/ABAC/SoD policies. | Stable principal mappings, approval states, required targets, revocation SLAs. |

The JSON, SQL, and Java examples in this lesson are **learning models**, not production schemas or drop-in code. When applying them to an enterprise, reconcile against **actual IdP vendors, SIEMs, workflow engines, databases, token profiles, risk policies, and target authorization mechanisms**, then test in authorized environments.

---

**Remember:** **Log correlation in IAM is more than stamping a `traceId` on every log line.** Connect **authoritative identities, business correlations, causal event references, reliable timestamps, approved entitlements, and effective API decisions** across **HRIS → IGA → IdP/SSO → SCIM → apps/PEPs**. In **Joiner–Mover–Leaver**, an access grant/revocation control is complete only when **required targets hold evidence that valid access `ALLOW`s and revoked access `DENY`s** per policy—never mistaking connector ACKs, SSO logouts, or log ingestion for real enforcement. Correlation proves valuable when paired with **privacy, provenance, audit integrity, reconciliation, SoD, service identity context, and transparent coverage**, enabling the detection of **residual access** and accurate investigation and remediation for the right person, right access, and right system.
