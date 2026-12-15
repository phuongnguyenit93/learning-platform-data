# Log retention in Identity Logging: policies for retaining, protecting, and purging IAM logs

**Log retention** is the set of policies and mechanisms determining **which log records must be kept, for how long, in which storage location and tier, who may access them, when they transition to long-term archives, and when they must be deleted or preserved under valid exceptions**. In Identity and Access Management (**IAM**), log retention determines whether an organization can **investigate a suspicious sign-in, prove an entitlement was approved, reconstruct a Joiner–Mover–Leaver event, or verify access revocation** weeks, months, or years later.

For example, an employee transfers from Accounting to Audit on Nov 01. On Dec 15, Security discovers the account previously executed an API call using the old accounting role. To analyze this, investigators need to know **which HR event triggered the Mover, when IAM sent the revocation request, whether the target app confirmed it, which tokens/sessions remained alive, and whether the request was Permitted or Denied**. If IdP logs are kept only 7 days while app logs keep 90 days and approval audits were purged unplanned, the evidence chain may be insufficient to conclude. Conversely, keeping every token, IP address, and user attribute indefinitely in logs creates **leakage risk, storage cost, and privacy exposure**.

This lesson belongs to the **Identity logging** chapter of the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE` module. The module examines the **Joiner–Mover–Leaver (JML)** identity lifecycle from verification, account creation, and provisioning to reviews, role shifts, and revocation—connecting **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and reducing residual access**. Here, **Log retention** acts as an evidence-governance layer across every stage, not merely a SIEM TTL parameter.

After studying this lesson, you can:
- Distinguish **retention, availability, indexing, archival, backup, immutability, legal hold, and deletion**.
- Classify IAM audit data to select **purpose, duration, storage tier, protection level, and deletion timing**.
- Design retention driven by **threat models, investigative needs, applicable obligations, and data minimization**, rather than copying unjustified "standard" timeframes.
- Build pipelines with coverage, integrity, audit trails, tiering, legal holds, and verifiable deletion.
- Connect identity logs to IdP/SSO, MFA, SCIM provisioning, PAM, authorization, access reviews, API keys, and non-human identities.
- Define KPIs, real-world scenarios, tests, review procedures, and retention lifecycle operations.

> **Principle:** Good log retention does not mean "keep everything as long as possible to be safe." It means **keeping the necessary evidence for a justified period, keeping unnecessary secrets out, protecting logs from unauthorized alteration/deletion, and proving timely deletion once no retention basis remains**.

## 1. Why does log retention matter to IAM?

IAM spans a distributed chain: HRIS, directories, IdP, SSO, IGA, PAM, SaaS apps, cloud IAM, databases, API gateways, and SIEM. One identity change emits events across many places, which do not automatically share log retention windows.

An investigation needs to reconstruct:
1. **Which human or workload** was the actual subject?
2. **What JML relationship and state** applied at the time of the event?
3. **Who requested and who approved** the access change?
4. **Which entitlement** was granted or revoked, and by which source?
5. **Did the target enforce** the change or merely accept a request?
6. **Which policy and version** drove `Permit`/`Deny`?
7. **Which session, token, or credential** was used?
8. **Which requests and business impacts** occurred?
9. **Are the logs complete, accurate, and intact**?
10. **Is an investigative gap** due to zero events or missing logs?

If IAM stores only one "user removed" line, investigators cannot know whether the target app **actually removed permissions**. If grant logs are kept yet revocation logs purge early, recertification reports may misjudge whether access persisted or was removed.

### 1.1. Two opposing risks

| Insufficient retention | Excessive or poorly protected retention |
| --- | --- |
| Cannot investigate activity predating deletion | Accumulates PII, behavioral metadata, and sensitive details |
| Cannot prove approvals/revocations | Amplifies breach impact if SIEM/archives are compromised |
| Hard to separate provisioning errors from API misuse | Increases storage, query, and operational overhead |
| Loss of evidence for late-discovered incidents | Retains data lacking any valid continuing purpose |
| Fails mandatory retention periods if applicable | May conflict with applicable data-protection principles |
| Lacks baseline data for trend analysis | Unmanaged log copies may linger indefinitely |

The objective is **defensible balance**: accurate, sufficient, necessary data, properly protected and properly purged.

## 2. Concepts to distinguish

| Concept | Meaning | Not equivalent to |
| --- | --- | --- |
| **Log collection** | Ingesting events from sources | Retaining them long enough |
| **Retention period** | Duration a record must/may be kept per policy | Logs stay fast-searchable throughout |
| **Searchable retention** | Duration logs remain in active search indexes | Total retention duration |
| **Archive** | Low-query storage with slower retrieval | System backups |
| **Backup** | Copies for disaster/data-loss recovery | Primary audit store querying individual events |
| **Immutability/WORM** | Controls resisting modification/deletion during configured windows | Stopping all data loss or super-admin actions |
| **Legal hold/preservation hold** | Temporarily suspending deletion of scoped evidence on valid grounds | Extending retention of all unrelated data |
| **Deletion/purge** | Removing data across defined managed scopes | Deleting only search indexes or hiding results |
| **Crypto-erasure** | Rendering encrypted data unreadable by destroying keys appropriately | Guaranteeing all copies/escrow keys were handled |
| **Data minimization** | Collecting/keeping only data needed for valid purposes | Deleting security evidence |
| **Retention schedule** | Matrix of data class – duration – final disposition | A single SIEM TTL |

### 2.1. Retention is not access session TTL

Do not confuse:
- **Session TTL**: how long a login session may remain active.
- **Token lifetime**: validity duration of an access token.
- **Credential expiry**: when an API key/certificate ceases to be valid.
- **Log retention**: how long **events** about them are stored.

For instance, an access token expires after one hour, yet events like "token issued," "privileged API Permit," or "revoke attempted" may require months of retention per policy. Never use token lifetime as the default audit TTL.

### 2.2. Retention is not detection window

SIEM's **detection window** might be 30 days, while related audit logs stay 365 days in an archive retrievable on demand. Conversely, a system might keep logs 2 years while alerting only over a few hours. Design both separately.

### 2.3. Retention does not equal completeness

Keeping logs "forever" still fails investigations if:
- Secondary APIs emit no events.
- Events drop when queues fill.
- Events lack subject/correlation IDs.
- Timestamps skew.
- Sources log only successful logins while dropping denied attempts.
- Logs are forged or altered prior to archiving.

**Long retention cannot fix low-quality telemetry.**

## 3. Lifecycle of an identity log record

A record can flow through these stages:

```mermaid
flowchart TD
    A["Identity event at HR / IdP / IAM / App"] --> B["Source log + secure emission"]
    B --> C["Collector / transport / queue"]
    C --> D["Validate schema + classify + minimize"]
    D --> E["Security hot index"]
    D --> F["Protected canonical archive"]
    E --> G["Detection / investigation"]
    F --> H["Evidence retrieval / audit"]
    G --> I["Incident / case evidence"]
    H --> I
    E --> J["Hot TTL / tier transition"]
    F --> K{"Retention due?"}
    K -- "Legal hold / approved preservation" --> L["Preserve scoped evidence"]
    K -- "No hold and eligible" --> M["Authorized purge / lifecycle delete"]
    L --> N["Review hold and release"]
    N --> K
    M --> O["Verify indexes / backups / replicas policies"]
    O --> P["Deletion audit without deleted payload"]
```

A record may exist as:
- **Original at the source system**.
- **Normalized copy** in SIEM.
- **Protected archive copy**.
- **Excerpted copy** in an incident case.
- **Copies** in backups, exports, or data lakes.

To declare "deleted," understand **all governed copies** and their respective policies rather than dropping only one index.

## 4. Classifying IAM logs before setting durations

Do not force one retention period onto all event types. Group by **usage purpose, risk level, evidentiary need, personal data content, and source**.

| Log category | Example events | Investigative value |
| --- | --- | --- |
| **Identity lifecycle/JML** | Joiner verified, Mover effective, Leaver initiated | Proves why an identity was created/changed/revoked |
| **Account provisioning** | SCIM CREATE/PATCH/DELETE, app disable, retries | Verifies targets applied changes |
| **Authentication/SSO** | Login success/failure, session start/end, SSO federation | Investigates account compromise, login behavior |
| **MFA** | Challenge success/failure, enrollment, factor reset | Investigates bypass or factor takeover |
| **Authorization** | PDP Permit/Deny, API actions, scope checks | Analyzes policy-violating access |
| **Entitlement change** | Role granted/revoked, group membership, direct app grant | Shows which permissions existed when |
| **Access request/approval** | Request, approve, reject, exception | Evidence of authority |
| **Access review/recertification** | `KEEP`, `REVOKE`, remediation verified | Proves periodic access checks |
| **SoD** | Conflict detected, transaction self-approval denied | Spots Separation of Duties violations |
| **PAM/emergency access** | JIT activation, break-glass, session commands | Evidence of elevated privileges |
| **Non-human/service identity** | Principal created, API key rotated, token exchanged | Traces workloads and credentials |
| **Policy/admin changes** | IAM rule modified, audit config changed | Detects control tampering |
| **Pipeline/collector health** | Source lag, dropped events, checksum mismatch | Evaluates evidence reliability |
| **Deletion/hold operations** | Hold created, purge approved, object deleted | Proves retention governance |

### 4.1. Second classification dimension: sensitivity

The same log category can hold:
- Identity ID, account ID, tenant ID.
- IP, device identifier, email address.
- Business object ID.
- Role and resource names.
- Session identifier/token fingerprint.
- Sensitive login details.
- App payloads containing personal data.

**Never store raw passwords, OTPs, TOTP seeds, access/refresh tokens, private keys, API secrets, session cookies, or recovery codes in identity logs.** Short retention never legitimizes logging secrets. If a source accidentally logged secrets, handle it as a **data/credential incident**, not just by setting a short TTL.

## 5. Structure of a defensible retention policy

A complete policy should define at least:

1. **Data category:** event type and purpose.
2. **Source systems:** IdP, IAM, PAM, SCIM, cloud, target apps, SIEM.
3. **Data owner/controller:** who decides durations and sharing.
4. **Security owner:** who operates the pipeline and protects logs.
5. **Business/legal basis:** investigative, audit, and applicable obligations.
6. **Retention start event:** milestone starting the log's age clock.
7. **Hot/searchable period:** how long fast queries are needed.
8. **Archive period:** how long on-demand retrieval lasts.
9. **Access control:** which individuals/teams may read.
10. **Protection:** encryption, tamper-evidence, backups, immutable storage.
11. **Hold exceptions:** when deletion freezes and who approves.
12. **Deletion method:** how expired records are disposed of.
13. **Evidence of deletion:** what proves purges executed.
14. **Review/version:** policy approver and update date.
15. **Scope/jurisdiction:** which data regions the policy covers.

### 5.1. Do not assert a universal "statutory" timeframe for all organizations

Real-world retention durations can be shaped by **data protection laws, cybersecurity regulations, financial/transactional obligations, contracts, industries, jurisdictions, and litigation/investigative demands**. These vary across data types, subjects, and contexts.

There is no universal figure like "all IAM logs must be kept exactly 1 year." In production designs, **Legal/Privacy/GRC** teams must check **applicable regulations in scope**, examine exceptions, and approve written policies. This material is not legal advice.

### 5.2. Illustrative *design* retention table, not a standard

| Example category | Searchable | Archive after hot | Purpose |
| --- | ---: | ---: | --- |
| Routine authentication telemetry | 30 days | Up to 180 days total | Investigating recent logins and trends |
| Privileged session metadata | 90 days | Up to 365 days total | Investigating privilege modifications |
| IAM grant/revoke + approval evidence | 90 days | Up to 730 days total | Reconstructing rights and control attestation |
| Source connector health | 14 days | Up to 90 days total | Pipeline quality and dropped events |
| Deletion/hold audit metadata | 90 days | Up to 730 days total | Demonstrating data governance |

**These numbers are purely illustrative**, not default recommendations or compliance commitments. Every organization needs an approved matrix; some events require shorter or longer retention, and excerpts inside investigation cases may follow distinct schedules.

### 5.3. Interpreting "total retention" accurately

If an event has:
- Hot: 30 days.
- Warm: next 60 days.
- Cold: next 275 days.

then **total retention is 365 days from the defined age-start milestone**, not 30 + 60 + 365. State explicitly whether tiers are **cumulative durations or milestone end-points**.

## 6. Choosing when the retention clock starts

A log carries multiple timestamps:

| Field | Meaning |
| --- | --- |
| `eventOccurredAt` | When the event happened at source |
| `sourceRecordedAt` | When the source wrote the log |
| `ingestedAt` | When the collector received it |
| `indexedAt` | When search indexed it |
| `archivedAt` | When data moved to archive |
| `policyEffectiveAt` | When the retention policy version took effect |
| `holdAppliedAt` | When an evidence hold applied |
| `deletionEligibleAt` | When the record becomes eligible for policy deletion |
| `deletedAt` | When deletion executed/was verified |

**Do not arbitrarily substitute `ingestedAt` for `eventOccurredAt`.** If an event arrives 20 days late, event-time retention yields a shorter post-ingest lifespan than expected. A separate **minimum ingest safety window** can be defined transparently without breaking legal constraints or over-retaining data.

### 6.1. Late-arriving events

Suppose an event happened Jan 01 yet reached SIEM on Feb 20 due to a network outage. Policy might measure:
- From event date, conditioned on not purging before verification processing completes.
- Or from collection/record creation if specific obligations require it.

**No single start point fits every dataset.** Base the milestone on justified purpose and obligations; encode it in policy rather than inferring from default database TTLs.

### 6.2. Timestamps require clear semantics and timezones

- Use timezone/offset-explicit timestamps, typically UTC.
- Synchronize source clocks and monitor clock skew.
- Never trust timestamps sent by untrusted clients.
- Distinguish *event occurred*, *ingested*, and *processed*.
- Keep source identifiers and sequences/correlations to reconstruct order when clocks drift.

## 7. Metadata enabling automated retention

Example of a normalized log schema:

```json
{
  "eventId": "evt-iam-90218",
  "eventType": "ENTITLEMENT_REVOKE_APPLIED",
  "eventCategory": "IAM_ACCESS_CHANGE",
  "subjectIdentityId": "iam-user-1042",
  "targetAccountRef": "finance-saas/account-418",
  "action": "entitlement.revoke",
  "resourceRef": "finance-saas/role/payment-maker",
  "requestId": "jml-mover-811",
  "actorType": "SYSTEM",
  "actorId": "scim-provisioner",
  "eventOccurredAt": "2026-11-23T02:00:11Z",
  "ingestedAt": "2026-11-23T02:00:17Z",
  "outcome": "APPLIED",
  "policyVersion": "jml-access-v6",
  "retentionClass": "IAM_ACCESS_CHANGE",
  "correlationId": "jml-811",
  "evidenceSource": "target-connector-readback"
}
```

**Synthetic data**: contains no passwords or tokens. Fields must undergo source and authenticity validation; never accept a `retentionClass` supplied by an arbitrary client to force early event deletion.

### 7.1. Retention class must be assigned by trusted systems

- Source event types and source classifications are governed.
- Policy mappings are versioned.
- Ingestion tiers determine/validate `retentionClass`.
- Never let an application payload pass `retentionDays: 0` or `legalHold: false` and be honored directly.
- Maintain a safe fallback for unclassified events: a quarantine/classification queue with an owner and deadline—neither keeping forever nor deleting immediately due to missing metadata.

## 8. Identity correlation: the same event across systems

One lifecycle event often appears under different names:

```text
HRIS    : worker-342 changed department
IAM     : identity iam-user-1042 role transition requested
IdP     : group finance-makers removed
SCIM    : PATCH group membership sent
SaaS    : entitlement removed from account-418
API     : payment.create denied for old session
Audit   : verification succeeded
```

To reconstruct the chain, retain:
- **Canonical identity ID** and native account IDs.
- Cross-system request/operation/correlation IDs.
- Event IDs and causation/parent IDs if present.
- Stable resource/entitlement IDs.
- HR effective time and technical execution times.
- Outcomes: `REQUESTED`, `ACCEPTED`, `APPLIED`, `FAILED`, `VERIFIED`.
- Policy/role mapping versions.

### 8.1. Related logs need not share identical retention

For example:
- Diagnostic HTTP retry logs can have short retention.
- Final revocation outcomes and approval records may stay longer.
- Business transaction audits follow business-specific policies.

**Keeping every identical raw request is unnecessary to reconstruct JML**, provided **trusted evidence records exist with sufficient fields and linkage**. Still, systems must not rely solely on mutable summaries lacking provenance or protection.

### 8.2. ID mappings over time

Emails/usernames change; account IDs get recycled in some systems. To interpret historical logs, retain:
- Stable identity IDs.
- Native account–identity mappings by effective interval.
- Mapping verification sources.
- Rename/rehire timestamps.
- Avoid guessing from display names or defunct emails.

**Retention for mapping/lineage must cover the span of related logs the organization still needs to interpret**, while adhering to minimization and deletion policies.

## 9. Retention for Joiner logs: from verification to provisioning

For **Joiner**, evidence usually spans:
1. Effective HR event.
2. Identity proofing/enrollment outcome and provenance.
3. Account creation and initial authentication.
4. Group/role/entitlement requests.
5. Approval/owner decisions.
6. IdP/SCIM/target provisioning operations.
7. Target readback and effective permissions.
8. MFA enrollment/credential setup events, without secrets.
9. SoD/least-privilege checks.
10. Failures/retries/escalations if provisioning lagged.

### 9.1. What to keep vs. what not to keep

| Evidence to keep | Do not keep in regular logs |
| --- | --- |
| `identityId`, source event ID, verification outcome | Raw ID photos/biometrics without strict legal basis, dedicated store, and policy |
| Approver, decision, timestamp | Initial passwords or OTPs |
| Entitlement ID, scope, approval ref | Secrets used to call provisioning APIs |
| SCIM operation ID, status, readback | Entire payloads carrying unnecessary sensitive HR fields |
| MFA factor enrolled event | TOTP seeds, recovery codes |
| Activation time and outcome | Verbatim session cookies/access tokens |

Log retention must pair with **privacy/data minimization**: record only enough evidence to prove the operation occurred and was authorized.

### 9.2. Wrongly provisioned Joiner

If a new account receives admin rights by mistake and loses them three days later, logs must answer:
- Who requested admin?
- Which rule/role mapping produced the grant?
- When did the target apply it?
- Were privileged actions executed during that window?
- When was revocation verified?

Retention sufficient for investigation must cover **delayed error discovery windows**, without necessarily keeping raw PII-laden HTTP payloads for the entire duration.

## 10. Retention for Mover: overlapping rights and change history

**Mover** easily causes **privilege creep** when old-role permissions linger after new-role permissions arrive. Preserve the chain:
- HR transfer/move event and `effectiveAt`.
- Desired access recalculated for the new role.
- Revocation requests for old access.
- Provisioning grants for new access.
- Target readbacks per entitlement.
- Sessions/tokens holding old access and their invalidation times.
- SoD assessments and time-bound exception decisions.
- Post-Mover verification.

### 10.1. Timeline example

```text
09:00 HR Mover: Maker -> Checker (effectiveAt).
09:01 IAM requests Maker revoke.
09:02 IdP group removed.
09:03 SaaS connector reports PENDING.
09:05 Checker assigned.
09:07 SaaS direct Maker grant still PRESENT.
09:08 SoD conflict detected.
09:10 Target direct grant removed.
09:12 Old session denied for Maker action.
09:13 Case marked VERIFIED_RESOLVED.
```

An investigation six weeks later needs logs showing **the 09:05–09:12 window carried potential overlapping access**, not just the final outcome.

### 10.2. Preserving the right policy version

If SoD policies or role mappings change later, investigators need **the rule version in effect at the time**. Never interpret historical events solely using today's policy.

**Do not keep full copies of every policy file forever just for versioning**; use immutable policy revision IDs and dedicated governance storage for policy configs on their own schedule.

## 11. Retention for Leaver: proving access was revoked

**Leaver** especially demands evidence of **when rights had to end** and **that rights actually ceased working**:

| Event/evidence | Meaning |
| --- | --- |
| HR termination effective | HR basis ended |
| IdP account disabled | One sign-in path blocked |
| SCIM/target deprovisioning requested | Operation dispatched |
| Target response `APPLIED` | Target acknowledged processing |
| Target readback account/role absent | Target no longer holds grant |
| PAM session terminated | Privileged session closed |
| Token/credential revoked or expired | Derived auth paths handled |
| API effective authorization `Deny` | Action no longer permitted |
| Residual access finding | Remaining access needing investigation |
| Closed with evidence | Completed per verification criteria |

### 11.1. "Revoke sent" is not "access gone"

If systems keep `SCIM DELETE requested` audits yet purge target readback logs early, deprovisioning success cannot be proven.

Maintain **lifecycle evidence records** linked by correlation ID and per-target status:
- `REQUESTED`.
- `ACCEPTED`/`PROCESSING`.
- `APPLIED`.
- `VERIFIED_REVOKED`.
- `PARTIAL`/`FAILED`/`UNKNOWN`.

### 11.2. Post-Leaver logs

After a user leaves, **attempts to use the old account** hold investigative value. Keep sufficient events to detect residual access, without turning logging or account mappings into an excuse to hold all HR personal data forever.

## 12. Authentication, SSO, and MFA log retention

This group helps detect:
- Password spraying/credential stuffing.
- Anomalous sign-ins.
- MFA fatigue or factor resets.
- Session fixation/abuse.
- Federation trust/configuration errors.
- Broken logout/session revocation.

| Events to have | Example fields to retain |
| --- | --- |
| Login attempted | Subject/account ref, client/app, timestamp, outcome |
| Login success/failure | Auth method class, status, appropriate risk signals |
| MFA challenged | Factor type, outcome, correlation |
| MFA enrollment/reset | Who requested, approver, method, timestamp |
| SSO token issued | Issuer, audience, client, token ID/fingerprint **without raw tokens** |
| Session revoked | Session reference/hash, cause, outcome |
| Federation policy changed | Issuer/trust config version, actor, approval |

### 12.1. IP addresses and devices

IPs, geolocation, and device fingerprints aid investigation yet constitute personal/behavioral metadata under some legal regimes. Ensure:
- Collect only fields serving defined purposes.
- Role-based access controls.
- Retention bounded by data classification.
- Avoid exporting data to tools lacking justification.
- For geolocation, log source and confidence; never treat estimated location as absolute proof.

### 12.2. Secret tokens are not loggable identifiers

Never log full JWTs, refresh tokens, authorization codes, session cookies, or MFA recovery codes. To link requests, use **token IDs (`jti`) or safely protected one-way fingerprints** correlated with principal/session metadata. Avoid putting raw bearer values into tracing baggage.

## 13. SCIM/Provisioning log retention

A SCIM flow can update many accounts, groups, and attributes. Retention must support:
- Reconciling desired vs. observed state.
- Troubleshooting grant/revocation failures.
- Investigating retries or out-of-order events.
- Analyzing role/group mappings.
- Proving JML SLAs.

Appropriate event:

```yaml
eventId: prov-evt-1182
eventCategory: IAM_PROVISIONING
operation: REMOVE_GROUP_MEMBER
sourceIdentityId: iam-user-1042
targetRef: saas-finance
targetAccountRef: account-418
entitlementRef: role-payment-maker
requestId: jml-mover-811
attempt: 2
operationStatus: APPLIED
readbackStatus: VERIFIED_ABSENT
policyVersion: provisioning-v9
eventOccurredAt: "2026-11-23T02:00:00Z"
ingestedAt: "2026-11-23T02:00:11Z"
```

**Do not store full SCIM requests/responses holding HR details** when audits need only IDs, changed field names, and states. If full payloads are required for debugging, isolate them in a separate log tier with shorter retention and stricter read permissions.

### 13.1. Retries can produce duplicate events

Retain `operationId`, `attempt`, and `sourceVersion` to distinguish:
- Retrying the same operation.
- Re-grant requests from stale callbacks.
- Target returning 202 pending.
- Reconciliation confirming application.

Keeping only the final event hides **residual exposure gaps** between retries.

## 14. Authorization, RBAC/ABAC, and PDP/PEP logs

An authorization architecture emits:
- **Policy decision logs** at the PDP: Permit, Deny, NotApplicable/Indeterminate depending on engine.
- **PEP enforcement logs**: whether APIs blocked or forwarded requests.
- **Business action logs**: whether transactions committed.
- **Policy/admin change logs**: edits to rights/rules.
- **Entitlement readbacks**: which roles/permissions targets hold.

### 14.1. Five evidence layers are non-equivalent

| Layer | Can affirm | Does not affirm |
| --- | --- | --- |
| PDP Permit | Policy engine decided to allow | Backend executed action successfully |
| PEP Deny | Controlled API path rejected call | No secondary API bypass exists |
| Business commit event | Business impact completed | Prior authorization was valid |
| IAM role assignment | Desired/assigned permission | Effective access across all targets |
| Target readback | Permissions visible at target at read time | Old tokens/sessions stopped working |

Retention should preserve **correlation IDs across layers** long enough for investigation. Full request/response bodies are rarely necessary when structured evidence records exist.

### 14.2. ABAC context can be sensitive

Policy decisions can rely on tenant, resource classification, risk score, device state, time, or location. Avoid dumping all attribute values unnecessarily just to explain a Deny; record:
- Rule/decision ID.
- Minimal investigative context claims.
- Policy version.
- Reason code that avoids leaking defensive strategies to clients.
- Evidence reference to protected sources.

## 15. PAM, privileged access, and emergency logging

For **PAM/JIT/break-glass**, organizations require stronger evidence due to high blast radius.

Log types:
- Eligibility/activation grants.
- Requester and approver.
- Session start/stop.
- Target/role/command metadata.
- Session recordings/videos or command transcripts.
- Credential checkout/rotation events.
- JIT expiry/revoke/readback.
- Emergency access post-use reviews.

### 15.1. Do not apply identical retention to transcripts and metadata

| Type | Characteristics | Considerations |
| --- | --- | --- |
| JIT grant metadata | Small, carries owner and timestamps | Often needs longer audit retention |
| Session command logs | Can contain file paths and sensitive data | Redaction and investigative access controls |
| Full session recordings | Large, risk of capturing PII/secrets | Dedicated retention, encryption, access approvals |
| Vault credential events | Proves checkouts/rotations | Must exclude secrets |
| Post-use review decisions | Evidence of conclusions and remediation | Link to incidents/cases |

**Video recording does not prove every API path is protected.** Moreover, terminal recordings may accidentally capture secrets; uncontrolled long retention expands exposure.

### 15.2. Break-glass when central auditing fails

Emergency access may run while IdP/SIEM are offline. Prepare for:
- Writing local/buffered events into protected areas.
- Restricting who can alter/delete them.
- Resynchronizing once the log pipeline recovers.
- Documenting telemetry outage windows and manual supplemental evidence.
- Verifying post-incident completeness.
- Independent post-use reviews.

**Never claim log retention succeeded if logs were never generated or never shipped to central storage.**

## 16. Service identity and non-human account logs

Non-human identities often outlive human user sessions and hold multiple keys/tokens. Key evidence:
- Service principal created/deleted.
- Owner/purpose registered/updated.
- API keys/secrets issued, rotated, revoked.
- Workload federation trusts modified.
- OIDC client credentials token exchanges.
- CI/CD deployment runs.
- Cloud role/resource grants modified.
- Service account usage and permission scopes.
- Verified service workload decommissioning.

### 16.1. Never log secrets

Never store raw:
- API keys.
- Client secrets.
- OAuth access/refresh tokens.
- Private keys.
- Database passwords.
- Kubernetes ServiceAccount bearer tokens.

Store **key IDs, credential versions, issuers/audiences, principal IDs, methods, outcomes, and request correlations**. If logging key fingerprints, ensure fingerprint generation neither leaks secrets nor permits unauthorized cross-dataset linking.

### 16.2. Ownership after Leaver

When a human owner leaves, the service identity may remain running in production. Log retention should keep:
- Old/new owners and handover decisions.
- Credential rotation/revocation evidence.
- Revocation of the departed person's admin access.
- Service purpose and workload status.
- Anomalous post-Leaver activity.

**Never assume deleting a human account revokes service API keys.** Log at the target and verify.

## 17. Designing storage tiers: hot, warm, cold

Long retention does not require keeping all logs in searchable SIEM indexes.

| Tier | Characteristics | Purpose |
| --- | --- | --- |
| **Hot** | Fast queries, typically higher cost | Real-time detection and active investigations |
| **Warm** | Queryable with higher latency | Recent investigations, trend analysis |
| **Cold/archive** | Cost-optimized, slower retrieval | Audits or retrospective investigations |
| **Case evidence store** | Scoped evidence with dedicated access approvals and lineage | Specific incidents/audits |
| **Backup/DR** | Recovery copies of logging infrastructure | Restoring after data loss |

### 17.1. Tiered policy example

Assume an approved total retention of 365 days:
- Days 0–30: hot index.
- Days 31–90: warm tier.
- Days 91–365: protected archive.
- Past day 365: purge if no legal holds/exceptions apply and related copies qualify.

This is a **mathematical illustration of tiering**, not a prescribed duration for all enterprises. Tier transitions must preserve **event IDs, timestamps, classifications, integrity, and access controls**.

### 17.2. Archives must be retrievable during incidents

An archive that "exists" yet nobody knows how to restore, takes weeks to fetch, or lacks decryption permissions **fails real investigations**.

Maintain:
- Minimal indexes/catalogs to locate partitions by time, tenant, and source.
- Query/restore runbooks.
- Periodic retrieval tests.
- Accessible decryption keys and approval workflows when needed.
- Retrieval SLOs aligned with incident severity.
- Audits of who accessed historical data.

### 17.3. Data locality and residency

If logs hold personal data or data subject to regional residency rules, **archive and backup locations** matter. Verify applicable obligations with Legal/Privacy, cloud provider contracts, and cross-region data transfers.

## 18. Immutable storage and preventing log alteration/deletion

IAM logs are prime targets after an attacker compromises an admin account. If an attacker both **grants privileges** and **deletes grant logs**, investigations become much harder.

Controls:
- Ship logs off source hosts via trusted channels.
- Separate **application admins** from **audit storage admins** per policy.
- Restrict index deletion, pipeline editing, and retention config changes.
- Object lock/WORM per platform capabilities and policy periods.
- Append-only/tamper-evident event stores.
- Change control, versioning, and approvals for policies.
- Hashes/digital signatures or manifests to detect alteration where appropriate.
- Test deletion/tampering attempts.

### 18.1. Immutability is not absolute

Never assert WORM is "undeletable by anyone" in every scenario. Effectiveness depends on:
- Provider retention-lock/governance modes.
- Tenant/account root admin powers.
- Encryption key replacement or account closure abilities.
- Versioning and replication.
- Risk of source log tampering **prior to ingestion**.
- Data loss incidents, misconfigurations, and backups.

**Anti-tampering requires integrity from source to archive**, not merely flipping an immutability flag at the destination.

### 18.2. Hash chains and manifests

Options:
- Hashing each log object.
- Manifests holding batch/partition hashes.
- Digital signatures with protected private keys.
- Hash chains or Merkle trees to spot altered/missing data.
- Periodic integrity checks and audited verification results.

Designs must govern keys/versions, canonical encodings, timestamps, and evidence scopes. **Valid hashes prove only that data matches what was hashed**, not that source events were truthful or that the pipeline captured everything.

## 19. Encryption and access control for historical logs

Longer retention increases protection obligations.

### 19.1. Encryption

- TLS or protected channels from source → collector → archive.
- Encryption at rest for indexes and archives.
- KMS/key rotation and key backups per policy.
- Separation between log-reading privileges and key-management privileges.
- Never place decryption keys inside the same easily compromised boundary as all logs.
- Disaster recovery tests: can legitimate archives be decrypted?

### 19.2. RBAC/ABAC for log readers

| Role | Permissions to consider | Restrictions |
| --- | --- | --- |
| SOC analyst | Query events for assigned investigations | Cannot alter/delete logs |
| IAM engineer | View needed provisioning/role events | Does not implicitly see all sensitive HR fields |
| Privacy officer | Review data classifications and deletion requests | Does not need raw credentials |
| Audit reviewer | View evidence within audit scope | Cannot modify evidence sources |
| Storage operator | Manage archive infrastructure | Does not need unrestricted payload decryption |
| Incident commander | Open cases/authorize preservation | Bounded and audited permissions |
| Retention administrator | Manage schedules per approval | Cannot unilaterally set infinite TTLs or drop holds |

**Never use shared admin accounts to access sensitive archives.** Log readers themselves must undergo JML, MFA, PAM/JIT when needed, and access reviews.

### 19.3. Log retrieval must also be logged

When querying/exporting historical data, record:
- Who requested it.
- Case/approval ID.
- Dataset, time range, and scope.
- Export method/destination.
- Timestamp and outcome.
- Expiration of the exported copy.

Never copy entire sensitive payloads into the retrieval audit log.

## 20. Data minimization, masking, and pseudonymization

An IAM event rarely needs as many fields as the raw HR record.

Examples:
- Need `identityId` and `employmentStatusChanged`; do not need full salary history.
- Need `MFA_RESET_APPROVED`; do not need full phone number or seed.
- Need `accessDenied` and `resourceId`; do not need sensitive raw request bodies.
- Need `credentialId` and `rotationOutcome`; do not need secrets.
- Need `SCIM_PATCH_APPLIED` and changed attribute keys; do not need all HR attribute values.

Techniques:
- Data field allowlists.
- Redaction at source/collector.
- Tokenization or keyed pseudonymization.
- Isolating highly sensitive payloads in separate policy-governed stores.
- Field-level access control.
- Retention classes by data type.
- Limits on third-party log exports.

### 20.1. Pseudonymization is not absolute anonymization

While a lookup table still maps identity IDs back to real people, logs remain linkable data. Thus **pseudonymized logs still require access governance and retention limits** per applicable requirements.

### 20.2. Avoid superficial masking

Masking a few email characters while leaving raw tokens, national IDs, or secret payloads exposed is inadequate protection. Inspect all fields, nested JSON, attachments, and stack traces.

## 21. Legal holds, incident preservation, and retention exceptions

During investigations, disputes, or valid preservation demands, specific log sets may need retention **beyond normal deletion schedules**. This is typically called a **legal hold** or **preservation hold** depending on organization and context.

A proper hold includes:
- Hold/case ID.
- Justification and approving authority.
- Specific data scope: subjects, systems, event classes, time ranges.
- Custodian and backup owner.
- Start timestamp and review schedule.
- Hold status and release criteria.
- Propagation to archives/replicas/exports.
- Audits proving data was preserved.

### 21.1. Holds are not licenses to keep everything forever

An incident hold for one principal in October does not justify keeping the entire enterprise's auth logs permanently. Scope must be **proportionate, justified, and reviewed**.

### 21.2. Conflict between deletion and holds

When a record reaches deletion age under an active hold:
1. Retain the record within approved scope.
2. Tag status `HELD` and audit it.
3. Never auto-release holds when TTL passes.
4. Upon hold release, **recalculate eligibility** against retention and active obligations.
5. Delete if no retention basis remains.

If personal-data erasure requests conflict with valid preservation obligations, **escalate to Legal/Privacy to determine resolution** rather than universally claiming "law always mandates keeping" or "requested means immediate purge."

### 21.3. Incidents discovered right before purge

Governance may allow Security to trigger a **time-bounded audited emergency preservation**, later reviewed by authorized approvers per policy. Never leave backdoors allowing any analyst to freeze all logs indefinitely.

## 22. Timely and complete log deletion

Once retention expires without active holds/valid exceptions, **execute real deletion** rather than merely unmarking searchable flags.

Locations where copies can reside:
- Source local logs.
- SIEM indexes and search snapshots.
- Data lakes/object archives.
- Replicas and multi-region storage.
- Backup/DR copies.
- Case attachments/exports.
- Data warehouses and analytics extracts.
- Test/debug copies.
- Third-party processors/subprocessors per contractual scope.

**Each location has its own lifecycle and deletion capability.** Never declare full deletion based solely on hot index expiration.

### 22.1. Backups are not an excuse to abandon retention

Backups may follow distinct purge mechanics: a record deleted from archives can linger in immutable backups until backup expiry. Organizations must:
- Document exceptions/lag per applicable requirements.
- Never use backups for ongoing out-of-purpose data processing.
- Govern restores: if deleted data returns to production, re-apply deletion/retention rules.
- Verify backup expiration schedules and encryption keys by design.

Never promise "instant deletion from all backups" if platforms cannot support it or preservation duties remain; **explain and govern technical/legal limits**.

### 22.2. Crypto-erasure

Destroying encryption keys for a dedicated dataset can render data unreadable if:
- Data was properly encrypted.
- No plaintext copies remain.
- No key copies or escrow keys persist.
- No alternate versions encrypted under different keys exist.
- Keys are genuinely destroyed via assured mechanisms.

This is not "absolute proof erasure" in every architecture. Audit KMS models, backups, caches, key escrow, and retention/hold requirements.

### 22.3. Deletion evidence must not re-store deleted payloads

Keep minimal metadata:
- Policy and retention class.
- Partition/object ID or hash/reference.
- Deletion batch ID.
- Time window.
- Hold check outcome.
- Actor/automation ID.
- Count/size, result, verification timestamp.
- Failures/escalations.

**Never copy deleted log contents into deletion audits**, which would create infinite retention outside policy.

## 23. Retention engine: calculating eligibility safely

A record is purged only when **all criteria hold**:
- Trusted retention class assigned.
- Accurate age-start milestone.
- Proper duration from versioned policy applied.
- Zero unreleased holds.
- Outside scopes carrying separate preservation obligations.
- No data/timestamp anomalies under investigation.
- Protection and audit requirements satisfied.

### 23.1. Policy-as-configuration example

```yaml
policyId: iam-log-retention-v5
ownerTeam: security-governance
approvedBy: privacy-and-security
effectiveFrom: "2026-11-01T00:00:00Z"
classes:
  AUTH_TELEMETRY:
    searchableDays: 30
    totalRetentionDays: 180
    clockStart: EVENT_OCCURRED_AT
    archiveTier: encrypted-cold-store
  IAM_ACCESS_CHANGE:
    searchableDays: 90
    totalRetentionDays: 730
    clockStart: EVENT_OCCURRED_AT
    archiveTier: protected-audit-archive
  COLLECTOR_HEALTH:
    searchableDays: 14
    totalRetentionDays: 90
    clockStart: SOURCE_RECORDED_AT
deletion:
  requireHoldCheck: true
  requireAuditEvidence: true
  retryPolicyRef: controlled-idempotent
access:
  approvalPolicyRef: audit-data-access-v4
```

**All durations in this example are synthetic illustrations, not legal standards or default recommendations.** Production configurations must undergo legal, contractual, and storage-capability reviews.

### 23.2. Eligibility selection pseudocode

```text
evaluateDeletionEligibility(logObject, now):
    policy = trustedPolicyVersionFor(logObject)

    if logObject.classificationUnknown:
        return HOLD_FOR_CLASSIFICATION_WITH_OWNER

    if logObject.timestampUntrusted:
        return NEEDS_INVESTIGATION

    start = validatedRetentionClockStart(
        logObject, policy.clockStart
    )
    dueAt = start + policy.totalRetentionPeriod

    if now < dueAt:
        return NOT_DUE

    if legalHoldService.hasApplicableActiveHold(logObject):
        return HELD

    if evidenceService.hasApplicablePreservation(logObject):
        return PRESERVED_WITH_APPROVED_SCOPE

    if logObject.storageInventoryIncomplete:
        return NEEDS_SCOPE_RECONCILIATION

    return ELIGIBLE_FOR_AUTHORIZED_PURGE
```

**Illustrative pseudocode**: calendar arithmetic and jurisdictions can be subtler than adding days; policy versions, reclassifications, hold priorities, and time sources must be explicitly defined.

### 23.3. Verifiable purge workflow

```text
runRetentionPurge(batchId, partition):
    require(authorizedRetentionJob(batchId))
    acquireVersionedLease(partition)

    manifest = listObjectsWithMetadata(partition)
    for each object in manifest:
        decision = evaluateDeletionEligibility(object, trustedNow())

        if decision != ELIGIBLE_FOR_AUTHORIZED_PURGE:
            recordSkipReasonWithoutPayload(object, decision)
            continue

        require(recheckActiveHoldImmediatelyBeforeDelete(object))
        result = deleteUsingTargetLifecycleMechanism(object)

        if result.acceptedButNotFinal:
            markPendingVerification(object)
            continue

        observed = verifyDeletionAcrossRequiredStoragePaths(object)
        if observed.confirmed:
            recordDeletionEvidenceWithoutPayload(object)
        else:
            openPartialOrUnknownDeletionFinding(object)

    releaseLease()
    publishBatchSummaryWithCountsAndFailures()
```

Production must add concurrent legal-hold handling, idempotency, provider API semantics, object versioning, replication, eventual consistency, backup policies, and access control. **Never build a purge job deleting logs based on client-supplied TTL fields.**

## 24. Race conditions between legal holds and purges

A dangerous race:
1. Deletion job checks and sees no hold.
2. Legal creates an incident hold.
3. Job deletes anyway using stale check results.

Controls needed:
- **Trusted hold registry checked right before deletion**.
- Versioned leases/transactions or platform-appropriate atomic locks.
- Clear precedence rules favoring holds over deletions.
- Audits for hold creation/release, purge decisions, and outcomes.
- Blocking deletion if the hold registry is unavailable per risk/policy.
- Reconciling late-arriving hold events.

**Never promise "atomic across clouds" if distributed platforms lack it.** For high risk, use quarantine/pending states, compensation, and independent verification.

## 25. Log sources, SIEM, and external storage

Events can be replicated:
- IdP audits → SIEM.
- PAM session metadata → log lake.
- SaaS admin logs → external collectors.
- Cloud trails → archives.
- Case evidence → GRC/case management.

### 25.1. Source and SIEM retention windows may differ

Sources may retain only 7/30/90 days by product tier, while enterprises require longer investigative retention. Ensure:
- **Collectors/exports pull before sources purge**.
- Health monitoring and alerts on collection failures.
- Bounded backfill strategies.
- Periodic completeness proof.
- Procedures when providers change retention plans or APIs.

**Buying longer SIEM retention cannot recover data deleted by the source before ingestion.**

### 25.2. Agreements with data processors

When SaaS/SIEM/cloud providers store logs, verify:
- Data residency locations.
- Default retention policies.
- Backup/replica handling.
- Deletion APIs and verification outcomes.
- Subprocessors and exports.
- Legal hold/immutability capabilities.
- Provider access logs and evidence availability.

Corporate policy must be backed by **concrete configurations and contracts**, not internal policy docs alone.

## 26. Pipeline reliability: never drop logs before retention begins

If logs drop prior to storage, retention policies cannot help. Protection layers:

| Layer | Risk | Control |
| --- | --- | --- |
| Source emitter | Events never logged | Audit hooks and coverage tests |
| Collector | Disconnection, crash | Buffering/retries, health checks |
| Queue/transport | Backpressure, duplicates, reordering | Durable queues, idempotency, sequencing |
| Parser | Schema errors or sensitive fields | Validation, quarantine, redaction |
| Indexer | Slow indexing | Ingest lag metrics and backlog alerts |
| Archive writer | Write failures or missing partitions | Manifests, checksums, retries |
| Lifecycle engine | Wrong TTLs, premature purges | Policy versions, hold checks, approvals |
| Retrieval | Archive unreadable | Periodic restore/access tests |

### 26.1. At-least-once delivery and duplicate events

Reliable pipelines retry when unsure writes succeeded, creating duplicates. Ensure:
- Stable event IDs.
- Source IDs and occurrence times.
- Deduplication where appropriate.
- Preserving original audit records/lineage.
- Never letting deduplication drop two genuinely distinct events with identical content.

### 26.2. Detecting data gaps

Monitor:
- Heartbeats per source.
- Expected vs. observed events by workload.
- Ingest lag and queue backlogs.
- Missing sequences.
- Collector permission errors.
- Backfill successes/failures.
- Coverage by target/tenant/region.
- Dropped/quarantined event counts.

**Dashboards lacking suspicious events might reflect silent sources.** Report `TELEMETRY_INCOMPLETE` rather than assuming safety.

## 27. Integrity and evidence chain of custody

For incidents or audits, prove:
- Which source produced the evidence.
- When and by whom/which system it was collected.
- Whether it was transformed/filtered/redacted.
- Hashes/manifests/signatures and verification outcomes.
- Who accessed, copied, or exported it.
- Any post-collection notes/amendments.
- Hold scope and current status.

### 27.1. Sample evidence manifest

```yaml
manifestId: evidence-collection-2026-011
incidentId: INC-481
sourceRefs:
  - idp-audit/tenant-17
  - iam-provisioning/prod
  - finance-api/security-events
timeWindow:
  from: "2026-11-01T00:00:00Z"
  to: "2026-11-23T23:59:59Z"
collectedAt: "2026-11-24T01:10:00Z"
collectorIdentityId: evidence-collector-prod
transformations:
  - token-redaction-v3
integrity:
  algorithm: SHA-256
  manifestHashRef: evidence-hash-011
storage:
  archiveRef: protected-evidence/INC-481
  holdId: hold-481
accessPolicyRef: incident-evidence-read-v2
```

IDs/values are illustrative. If a collection applied redaction, document **whether originals still exist per policy** and which purposes the transformed copy serves.

### 27.2. Hashes cannot cure omitted events

An accurately hashed archive missing events from a critical API still holds **evidence gaps**. Chain of custody must pair with **coverage reports and source inventories**.

## 28. Monitoring retention policy changes

Retention settings are a **sensitive control plane**. An attacker empowered to alter policies can:
- Slash retention to minutes.
- Disable collectors.
- Stop IdP exports.
- Delete archives.
- Lift legal holds.
- Disable audit access.

Enforce:
- RBAC/SoD between policy editors and approvers.
- Change requests/approvals and versioning.
- Independent audit logs for retention policy changes.
- Alerts when durations drop abruptly.
- Pre-deployment scope reviews.
- Rollback/recovery plans.
- Active security incident checks before allowing deletions.
- Tight controls on service accounts capable of modifying lifecycle rules.

### 28.1. Does a new policy version apply to historical logs?

Never assume "yes" or "no" universally. Explicitly decide:
- Whether policy applies retroactively or only to new events.
- Minimum obligations for historical data.
- Actions when retention increases or decreases.
- Links to holds, evidence cases, and data rights.
- Storage-tier migration plans.
- Evidence of Legal/Privacy/Security approvals.

**Reducing retention must never become an unapproved way to purge investigative logs.**

## 29. Retention for security incidents and case evidence

A finding/incident can link logs from many sources. Maintain at least two retention classes:
1. **Source/security logs** following data schedules.
2. **Case evidence** extracted with dedicated investigative scope and purpose.

A closed case may retain evidence for an additional justified period; conversely, having one case does not justify keeping all SIEM data indefinitely.

### 29.1. Opening a case does not imply automatic legal hold

Define explicit workflows:
- Which events trigger time-bounded preservation (if permitted by policy).
- Who approves holds.
- Subject/resource/time boundaries.
- Propagation to archives/replicas.
- Release conditions upon case closure.
- Periodic audits and reviews.

### 29.2. Exports during investigations

CSV/JSON exports become **log copies outside automated purge reach**. Require:
- Encryption and narrow read permissions.
- Dedicated TTLs/retention.
- Case ID and owner.
- No emailing or public link sharing.
- Verified deletion when justification ends.

## 30. Retention and user privacy

IAM logs inevitably reflect **user activity histories**. Principles:
- Defined collection purposes.
- Collecting/retaining only necessary fields.
- Restricting secondary uses.
- Need-to-know access controls.
- Bounded durations, timely deletion.
- Reviewing vendor contracts and data locations.
- Processes to handle individual data requests per applicable obligations.
- Never repurposing security logs for unauthorized employee surveillance without basis.

### 30.1. Do not treat all deletion requests identically

An identity or personal-data deletion request **does not automatically erase all security audit evidence** while valid retention obligations stand. Conversely, **"for security" is not a blanket infinite exemption for all data**. Evaluate per legal scope, purpose, and approved policies.

### 30.2. Subject access and third-party rights

One log may reference multiple subjects (requester, approver, reviewer, admin). When fulfilling valid access requests, assess **other individuals' rights, system security, and legal obligations** prior to release.

## 31. Auditing retention: prove rather than declare

A log retention program must generate evidence answering:

| Audit question | Evidence |
| --- | --- |
| Does a policy exist? | Version and approvals |
| Is data classified? | Data catalog and retention classes |
| Which durations apply? | Rule mappings and effective dates |
| Are logs completely collected? | Source coverage and ingest health |
| Are logs intact? | Hashes/manifests, immutable storage settings |
| Who can view/delete? | RBAC/ABAC, access reviews |
| Are archives retrievable? | Restore/retrieval tests |
| Are holds enforced? | Hold registry, approvals, `appliedAt` |
| Do expired logs purge? | Purge jobs and deletion evidence |
| Do out-of-policy copies exist? | Backup/export/subprocessor inventories |
| Are policy edits controlled? | Change approvals and audit trails |
| Are incidents/exceptions handled? | Findings, owners, SLAs, remediation |

**Never hand over a screenshot of a "retain 365 days" setting and claim the control works.** Test that **data is kept completely, resists unauthorized changes, and deletes on time**.

## 32. KPIs and measuring retention quality

| KPI | Meaning |
| --- | --- |
| **Coverage of critical IAM event classes** | % of required sources/events captured |
| **Ingestion completeness** | Missing or unverified partitions/events |
| **Ingestion lag** | Delay from occurrence to searchable/archived |
| **Archive integrity verification pass rate** | Status of integrity checks |
| **Hot/warm/cold distribution** | Tier breakdown and retention costs |
| **Search/retrieval SLA** | Ability to pull logs during incidents |
| **Objects past retention due** | Overdue data awaiting purge |
| **Premature deletion incidents** | Early or out-of-scope deletions |
| **Active holds without recent review** | Stale unmonitored holds |
| **Hold propagation coverage** | Which copies are actually preserved |
| **Deletion verification rate** | % of purges with evidence |
| **Unclassified events backlog** | Events lacking retention class |
| **Secrets-in-logs findings** | Mis-logged credential risks |
| **Sensitive log access anomalies** | Unusual queries/exports |
| **Retention policy changes** | Control over config edits |
| **Post-Leaver access audit availability** | Ability to reconstruct residual rights |
| **Incident evidence retrieval success** | % of multi-source evidence pulls succeeding |
| **Backup/export deletion reconciliation** | Sync rate of deletions outside primary archives |

### 32.1. Measure coverage before "long durations"

A SIEM keeping logs 3 years yet ingesting only 40% of apps offers weaker control than one keeping approved durations with 100% of critical sources.

### 32.2. Report `UNKNOWN` honestly

When lacking read rights, unable to inspect an archive region, or facing unclear backup lifecycles:
- Record `UNKNOWN`/`INCOMPLETE`.
- Assign an owner and investigation deadline.
- Never report `PASS` merely because no error events fired.
- Never auto-delete records awaiting classification or hold checks if policy requires blocking.

## 33. Scenario 1 — Leaver retains an API key after departure

An leaves on Sep 01. IdP disables the human account, yet an API key An created for an integration remains active. On Oct 20, Security sees the key calling production APIs.

### 33.1. Logs that must be retained

| Source | Event/evidence |
| --- | --- |
| HR/IAM | Leaver `effectiveAt`, account disable |
| API key registry | Key owner, principal, `createdAt`, status, rotation |
| Vault | Who held credential read/rotate rights |
| Target API | Request action, resource, outcome, key ID |
| Provisioning | Revoke request/target readback if any |
| Access review | Decision whether to retain key for active workload |
| Incident case | Triage, remediation, effective denial |

### 33.2. Analysis

One log alone cannot conclude **An personally used the key after leaving**; a legitimate job might still use the key An created. Verify:
- Did the key bind to a personal account or a service principal?
- Which workload uses it?
- Was ownership transferred?
- Was the credential compromised?
- Are scopes and actions used appropriate?

**Retention must preserve links across Leaver, key provenance, owner transfer, and actual API usage** with minimal data and zero raw keys.

### 33.3. Lesson

Keeping only 7 days of API logs lets teams see today's detection 45 days later, **yet prevents reconstructing prior requests** once purged. Base retention on **detection lag and risk**, not disk capacity alone.

## 34. Scenario 2 — Mover and late-discovered overlapping rights

Binh transfers from `payment-maker` to `payment-checker`. Four weeks later, auditors find Binh self-approved a previously created invoice.

Required logs:
- HR transfer event and `effectiveAt`.
- Role assignments/revocations.
- IdP group membership history.
- SCIM target operations.
- Business transaction creator and approver IDs.
- PDP/PEP decisions.
- Session/token lifecycles.
- SoD findings and remediation.

**Keeping only current entitlement snapshots** shows Binh is currently just a Checker, hiding what stood on transaction day. Retention for **state-transition events** and **business commit evidence** must cover historical reconstruction.

### 34.1. Not every log shares one duration

HTTP debug logs can stay briefly; transaction records, approvals, and SoD decisions can belong to longer approved classes. The goal is **keeping necessary evidence**, not keeping raw payloads of every request.

## 35. Scenario 3 — IdP exports only 30 days, investigations need 180 days

A SaaS IdP limits native audit queries to 30 days under its service tier. Security policy requires 180 days for retrospective investigations.

Design approach:
1. Identify **actual source retention** and export APIs.
2. Schedule collectors frequently enough to pull events before source purge.
3. Protect collector credentials, avoiding unnecessary global admin rights.
4. Use checkpoints/sequences or timestamps+IDs with overlap to avoid gaps.
5. Store records in classified archives and verify checksums/completeness.
6. Alert when exporters lag past thresholds.
7. Test post-outage backfills.
8. Run purges in the archive per approved retention class.

**Never claim 180 days of evidence if the exporter was down 50 days with no backfill.**

## 36. Scenario 4 — Legal hold arrives while purge is running

An investigation needs PAM logs from Oct 01–31 while scheduled archive purges are about to drop that partition.

Required flow:
- Register the hold with case ID, owner, and exact scope.
- Halt/quiesce relevant purges while the hold applies.
- Confirm partitions/objects carry hold markers everywhere required.
- Audit `holdAppliedAt` and purge decisions.
- When the case closes, reviewers release the hold.
- Re-evaluate eligibility; never delete if other obligations remain.
- Log post-hold deletion evidence.

### 36.1. What if a partition was purged before the hold took effect?

Never claim the data still exists. Document the **exact window and real state**; check valid backups, alternate sources, or already-extracted evidence; notify responsible leads if preservation was affected.

## 37. Scenario 5 — Over-retaining logs exposes sensitive data

An organization stores raw authentication request bodies indefinitely. A debug logger inadvertently recorded access tokens. When SIEM suffers unauthorized access, attackers can read them.

Lessons:
- Secrets **must stay out of logs** from the start.
- Long retention expands the blast radius of exposed records.
- Block credential logging at sources/collectors and handle already-written copies.
- Enforce need-to-know access.
- Audit data accesses and exports.
- Rotate/revoke impacted tokens/secrets per incident response.
- Set justified minimum retention periods and purge accurately.

**Cutting retention alone does not fix the flaw** if the pipeline keeps logging fresh secrets.

## 38. Scenario 6 — Backup restore resurrects deleted logs

Operations restores a data lake from an old backup. Records previously purged on schedule reappear.

Required controls:
1. Keep retention metadata and deletion manifests outside the restored backup.
2. Quarantine restores so un-reconciled data cannot be queried yet.
3. Re-run policy and hold checks.
4. Delete or re-protect data lacking justification.
5. Audit recovery, reconciliation, and when the archive reopens.
6. Review backup deletion policies if wide gaps exist.

**System recovery is not an automatic exemption from retention/deletion rules.** Restores must preserve auditing and data compliance within valid scopes.

## 39. Log retention system test matrix

| Scenario | Expected outcome |
| --- | --- |
| Event classified `AUTH_TELEMETRY` | Correct class and policy version applied |
| Event lacks classification | Quarantined/assigned owner, never auto-deleted immediately |
| Client sends `retentionDays:0` | Never overrides retention rules |
| Event arrives 20 days late | Uses policy-defined clock start, no ad-hoc guessing |
| Anomalous future timestamp | Alerts/checks clock or source trust |
| Hot period ends | Transitions tiers without deleting before total retention ends |
| Archive reaches due date under active hold | Not purged; reason audited |
| Hold covers one identity/time range | Does not freeze unrelated data indefinitely |
| Hold released | Re-evaluates all obligations |
| Hold created concurrently with purge | Race control prevents wrongful deletion |
| Record reaches due date with zero holds | Purged per policy with deletion metadata saved |
| SIEM index deleted while archive stays | Does not claim all data deleted |
| Copies in data lake/backups | Follow independent lifecycles and reconciliation |
| Backup restore brings back deleted logs | Reconciled prior to opening queries |
| WORM-protected object | Cannot be deleted against approved protection rules |
| Application admin tries deleting audits | Blocked, audit alert raised |
| Retention admin cuts TTL without approval | Policy edit blocked/escalated |
| Reader queries sensitive HR field | RBAC/ABAC denies per need-to-know |
| SOC exports historical data | Scoped, approved, access-logged, TTL-bound |
| Raw access token enters log | Redacted/incident handled, unacceptable |
| Event holds nested PII | Field minimization applied structurally |
| Hash integrity mismatch | Finding created; archive not trusted blindly |
| Valid manifest yet source omitted events | Coverage alert raised, not marked complete |
| Collector disconnects | Backlog/lag alert and durable buffering |
| Event delivered twice | Deduplicated by event ID preserving provenance |
| SCIM retries multiple times | Operation attempts and outcomes linked accurately |
| Mover old rights linger at target | Grant/revoke/readback logs sufficient to reconstruct |
| Leaver old token Permits | Effective access evidence saved per policy |
| PAM break-glass during SIEM outage | Local/buffered/manual audits backfill-checked |
| Service account owner Leaver | Owner transfer, key rotation, and usage audited |
| Policy version changes retroactively | Authorized review and migration |
| Target keeps less than policy | Collector/exporter pulls before source purge |
| Cloud archive read fails | Retrieval test FAILS; owner remediates |
| Region/tenant data missing due to lacking rights | `UNKNOWN`/`INCOMPLETE`, never reported clean |
| Deletion API returns 202 | `PENDING_VERIFICATION` until confirmed |
| Purge batch retries | Idempotent, never deletes out of scope |
| Local vs. UTC clocks differ | Timepoints normalized accurately |
| Case evidence has separate retention | Scope and owner verified |
| Deletion audit log carries raw payload | Blocked as out-of-policy retention copy |

**Tests must include retained samples, purgeable samples, held samples, and missing-data samples.** A unit test checking object age alone does not prove full pipeline compliance.

## 40. IAM log retention design and operations checklist

1. Are **JML, authentication/SSO/MFA, authorization, SCIM, PAM, access review, service identity, and pipeline health logs** fully classified?
2. Does every class have an **approved purpose and duration**?
3. Were Legal/Privacy/GRC obligations verified in scope rather than copying a "standard" timeframe?
4. Are **searchable periods, total retention, archives, case evidence, and backups** distinguished?
5. Are retention clock-start milestones and late-event policies explicit?
6. Do events carry reliable identity IDs, native IDs, correlations, policy versions, source times, and outcomes?
7. Are requested, accepted, applied, and verified separated for grants/revocations?
8. Are passwords, tokens, API keys, OTPs, private keys, and unnecessary PII kept out of logs?
9. Do any SaaS sources keep only a few days and require pre-purge export?
10. Do collectors track **coverage, heartbeats, lag, backlogs, and dropped events**?
11. Are pagination, missing scopes, duplicate events, and reordering handled?
12. Do hot/warm/cold transitions preserve audit semantics and integrity?
13. Do archives enforce encryption, RBAC/ABAC, and logging of historical reads?
14. Are application admins blocked from altering/deleting audits?
15. Are WORM/tamper-evidence controls aligned with the threat model?
16. Do hashes/manifests check both integrity and coverage?
17. Are **historical log retrievals** tested against SLOs including decryption keys?
18. Are legal holds approved with scopes, owners, reviews, and release processes?
19. Do hold checks guard against races with purges?
20. Do purges validate trusted policy sources without trusting client-sent TTLs?
21. Is deletion verified across archives, indexes, replicas, and backups per applicable mechanism?
22. Do deletion audits **exclude deleted payloads**?
23. Do backup restores re-run retention/deletion reconciliation?
24. Are all case exports, CSVs, screenshots, and third-party log recipients governed?
25. Is sensitive log read access governed by need-to-know and access reviews?
26. Does JML for SIEM/archive admins itself block residual access?
27. Do retention policy edits have approvals, versions, audits, and regression tests?
28. Are KPIs tracked for coverage, overdue purges, premature deletions, hold reviews, and retrieval success?
29. When sources drop events or scopes fail, do dashboards show `UNKNOWN`?
30. Can you clearly answer **"why is this log kept until that date, who may view it, and when is it guaranteed deleted?"**?

## 41. Self-check questions

**Q1.** SIEM keeps searchable logs 30 days and archives 365 days. What is the total retention?

**Answer:** Inspect the exact configuration semantics. If archive means "until day 365," **total is 365 days**; if "another 365 days after 30 hot days," total is 395 days. Policies must explicitly state cumulative vs. milestone durations.

**Q2.** An OAuth token expires in one hour. Should token issuance logs delete automatically after one hour?

**Answer:** Not by default. Token lifetimes and event retention are separate policies. Issuance/usage/revocation logs may be needed for investigations; keep safe metadata only, never raw tokens.

**Q3.** An IdP retains only 30 days of audits, yet the enterprise needs 180-day investigations. What must be done?

**Answer:** Deploy collectors/exports pulling before IdP purges into a protected archive, monitoring completeness, backfills, retrievals, and policy deletion. Increasing SIEM retention alone never recovers already-purged source records.

**Q4.** If a log file is marked immutable, does that guarantee all unauthorized activities were logged?

**Answer:** No. Immutability protects stored data per platform limits; it does not prove sources emitted every event, collectors stayed healthy, or events held all fields.

**Q5.** A log holds a raw password yet sits encrypted in an archive. Can it stay long-term if storage is secure?

**Answer:** It should not. Secrets do not belong in logs. Block at the source, remediate exposed records, and rotate credentials per risk. Encryption does not replace minimization.

**Q6.** A Mover's overlapping rights are discovered six weeks later. Is the current entitlement snapshot enough to investigate?

**Answer:** No. Historical HR `effectiveAt`, grants/revokes, IdP/SCIM target responses, policy versions, tokens/sessions, and action/PEP logs across the relevant interval are needed.

**Q7.** A record reaches deletion age yet sits under an active legal hold. Can it be purged?

**Answer:** Not within the valid hold scope. Preserve, audit, and review the hold. Once released, recalculate all obligations before purging.

**Q8.** The hot index was deleted. Can you say all logs were deleted?

**Answer:** No. Account for archives, replicas, backups, case exports, source data, and third-party copies per policy; deleting an index does not delete all copies.

**Q9.** Why separate `eventOccurredAt` and `ingestedAt`?

**Answer:** Events can arrive late. Using the wrong anchor skews log age and purge timing; each retention class must specify its clock start explicitly.

**Q10.** An event lacks a retention class. Should it receive the shortest TTL to save space?

**Answer:** No. Classify via trusted sources/policies or quarantine with an owner and SLA; never let clients pick early deletion or infinite retention.

**Q11.** Why log reads or exports of audit archives?

**Answer:** Because archives hold sensitive data and investigative evidence. Access logging detects abuse, tracks chain of custody, and proves authorized access.

**Q12.** PAM logs show an emergency session ended. Does that prove all elevated privileges are gone?

**Answer:** No. Combine JIT grants, target roles, derived tokens/credentials/sessions, and readback/effective authorization logs per architecture.

**Q13.** If an enterprise keeps logs 10 years, can it always investigate any incident?

**Answer:** No. Missing coverage, wrong timestamps, altered logs, or unretrievable archives render long retention useless—while over-retention drives costs and privacy risks.

**Q14.** Should legal holds remain open forever without review?

**Answer:** No. Holds require justification, owners, scope, review cadences, and release once obligations end. Never use holds to retain all data indefinitely.

**Q15.** Why can restoring from a backup violate retention?

**Answer:** Old backups may contain records already validly purged. Restores must reconcile policies, holds, and deletion manifests before reopening data for use.

**Q16.** Does `KEEP` in access recertification permit keeping all logs of that permission indefinitely?

**Answer:** No. `KEEP` validates business need for the entitlement; **audit event** retention follows separate data policies and obligations. Never conflate permission lifecycles with log lifecycles.

## Conclusion

**Log retention in Identity Logging is end-to-end evidence governance across the IAM lifecycle, not merely a SIEM TTL setting.** A sound design starts from **event classification, investigative/audit purposes, and applicable obligations**, defines age-start milestones, searchable vs. archive durations, storage/security controls, legal holds, and evidenced deletion. Logs must preserve **identity, correlation, policy versions, source timestamps, target outcomes, and integrity** to reconstruct **Joiner–Mover–Leaver** actions, SSO/MFA sessions, SCIM provisioning/deprovisioning, RBAC/ABAC rights, PAM/JIT, and service identities—without turning archives into caches for tokens, passwords, or unnecessary personal data. Measure **coverage, ingest lag, archive retrievals, hold propagation, and purge verification**, because logs never emitted or dropped before ingestion cannot be rescued by long retention. Success is not "keep logs forever," but **keeping the right evidence for a valid duration, protecting it from unauthorized editing/deletion, retrieving it when needed, and deleting it accurately on time once no basis remains**.
