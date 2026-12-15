# Hands-on Project: Revoking Access on Leaver

> **Chapter:** Hands-on Project  
> **Topic:** Revoke on Leaver  
> **Context:** IAM Identity Lifecycle module following the **Joiner–Mover–Leaver (JML)** model. This project practices ingesting termination events, verification, blocking login, revoking accounts/permissions/credentials, reconciling applications, auditing, and remediating **residual access**. Connects with **IdP, SSO, SCIM, RBAC/ABAC, and service accounts**.

## 1. Objectives and Final Deliverables

In this project, you play an IAM engineer tasked with designing a **safe offboarding flow for someone leaving the organization (Leaver)**. The environment includes HRIS, IdP, multiple applications, several API keys, and at least one legacy system lacking full automation support.

You do not merely write an account-disable command. A Leaver request is considered **complete** only when in-scope access paths are invalidated per policy, backed by **state readback evidence** or transparently documented as exceptions with owners. A single success response from an IdP or HTTP API does not prove all tokens, sessions, and application permissions are revoked.

### 1.1. What You Will Practice

1. Verify **Leaver events with authoritative sources**, stable subject IDs, effective times, and urgency modes.
2. Map **access paths** from HR identity to IdP/SSO, SaaS apps, non-SCIM systems, direct grants, sessions, API keys, and PATs.
3. Define **desired state** for departed staff: no unauthorized access remains, while records or data may be retained per policy.
4. Implement an orchestrator and revocation adapters for multiple targets supporting **retries, idempotency, late events, and partial failures**.
5. Perform **readback** from targets, detect residual access, and create remediation tasks with accountable owners.
6. Establish an audit trail, acceptance criteria, and metrics such as **leaver revocation latency**.
7. Explain how to handle **service accounts/workload identities** owned by departing staff without inadvertently disrupting active systems.

### 1.2. Deliverables to Submit

| Deliverable | Content | Evidence |
| --- | --- | --- |
| Architecture diagram | HRIS/sponsor, orchestrator, IdP, apps, credentials, audit | Diagram and trust boundaries |
| Event specification | `subjectId`, `eventId`, `sourceVersion`, `effectiveAt`, planned/emergency mode | Sample event JSON and validation rules |
| Offboarding matrix | What to revoke per target, how, who confirms | Target inventory with owners |
| Orchestrator | Ingests events, determines target access, executes, and reads back | Repeatable code or mock |
| Test suite | Planned, emergency, duplicate, failure, late event, residual PAT | Expected/Actual/PASS–FAIL |
| Audit trail | Source, approval, actions, readback, timestamps, exceptions | Records with correlation IDs |
| Runbook | Handling offline apps, unrevocable tokens, missing accounts | Containment and escalation steps |
| Acceptance report | VERIFIED, PARTIAL, FAILED, UNKNOWN targets; open residuals | Summary table with owners |

### 1.3. Scope and Safety Principles

Execute in an **authorized lab environment** with **simulated** employees, apps, tokens, and data. Never test locking, token revocation, or login checks against real company accounts. API endpoints, IDs, and secrets in this guide are illustrative examples and never for production use.

**Leaver does not equal data deletion:** disabling login and revoking permissions and credentials are access management actions; permanently deleting accounts and data requires separate workflows, retention schedules, and legal obligations. An *inactive* account retained properly under policy is not necessarily residual access.

## 2. Business Problem and Acceptance Criteria

Simulated enterprise **DemoCo** operates five systems:

| System | Function | Access Paths | Revocation Method |
| --- | --- | --- | --- |
| **Corp IdP** | SSO authentication, MFA, groups | SAML/OIDC, IdP sessions | Disable user; revoke IdP-controlled sessions/refresh tokens |
| **CRM SaaS** | Tickets and customer data | SSO, SCIM account, direct ACL | Set user inactive, remove groups/ACLs, check app sessions |
| **Finance Portal** | Financial reporting/reconciliation | SSO and internal roles | Disable app account or revoke roles via dedicated API |
| **Code Hosting** | Repositories and automation | SSO, PAT, SSH keys, repo membership | Remove member, revoke personal PATs/keys, transition dependent automation |
| **Legacy VPN** | Remote access | Separate account/credential | API or manual step with owner and evidence |

**Persona:** Lan, immutable ID **EMP-LAB-041**, works in Support. Lan uses CRM, Finance Viewer, and code hosting; previously Lan received a **direct grant `customers:export`** and created a PAT used in a pipeline.

**Event:** HRIS confirms Lan leaves on **2026-11-30 at 17:00 +07:00**. At the effective timestamp, invalid access paths must be blocked, workflows handed over, and evidence recorded. A second variant is an approved **emergency Leaver** requiring immediate blocking per runbook.

### 2.1. Desired State

| Object | State After Effective Leaver | Misconceptions to Avoid |
| --- | --- | --- |
| HR identity | Terminated per valid source event | HR status change does not automatically lock every app |
| IdP account | Disabled, no new SSO; in-scope sessions handled | Disabling IdP does not automatically terminate all app sessions |
| CRM | No valid app rights, user inactive or equivalent policy | SCIM `active=false` does not by default revoke all API keys |
| Finance | No roles/access tied to ended relationship | Removing IdP groups does not remove direct grants inside Finance |
| Code Hosting | No repo membership/PAT/SSH keys belonging to Lan | Blocking web UI alone does not stop API tokens from running |
| VPN | No valid remote login path | Non-SCIM systems still require accountable owners |
| Digital assets | Workflows, dashboards, and repos reassigned properly | No need to keep Lan's account active solely for handover |
| Data/records | Retained or processed per applicable policy | Do not auto-purge permanently on Leaver |

### 2.2. When Can COMPLETED Be Recorded?

A clear **definition of done** is mandatory:

- HRIS event is verified from a trusted source with exact `subjectId`, timestamp, and authority.
- Every **mandatory in-scope** target has verified that accounts/permissions/credentials requiring revocation are inactive per policy.
- Sessions, tokens, keys, local rights, and direct ACLs have documented handling paths and evidence.
- No stale Joiner/Mover jobs can re-grant access against Leaver state.
- Owner handover and data retention are completed or tracked as separate audited tasks.
- Any unresolved exceptions are marked **PARTIAL/FAILED/UNKNOWN** with owner, risk tier, and due date; never falsely report full completion.

In the lab, intentionally inject a failure to observe an overall **PARTIAL** state even when four of five targets are VERIFIED.

## 3. End-to-End Revocation Flow Architecture

~~~mermaid
flowchart TD
    HR["HRIS / Sponsor\nLeaver event"] --> IN["Ingest + Authenticate source"]
    IN --> VALID{"Event valid?\nVersion and effective time right?"}
    VALID -->|No| QUAR["Quarantine / investigate / audit"]
    VALID -->|Yes| DES["Compute desired state\nNo invalid access remains"]
    DES --> DISC["Inventory target accounts\nGroups + ACL + tokens"]
    DISC --> ORCH["Offboarding Orchestrator"]
    ORCH --> IDP["IdP adapter\nDisable + session"]
    ORCH --> SCIM["CRM SCIM adapter\nActive + groups"]
    ORCH --> APP["Finance / Code adapters\nRoles + PAT + SSH"]
    ORCH --> MANUAL["VPN manual task\nOwner + due date"]
    IDP --> REC["Readback / Reconciliation"]
    SCIM --> REC
    APP --> REC
    MANUAL --> REC
    REC --> RESULT{"All mandatory targets VERIFIED?"}
    RESULT -->|Yes| DONE["COMPLETED\nAudit + handover"]
    RESULT -->|No| EX["PARTIAL / FAILED\nRetry + escalation"]
    EX --> REC
    ORCH --> AUD["Audit trail"]
    REC --> AUD
    EX --> AUD
~~~

### 3.1. Component Roles

1. **Identity Source:** HRIS or sponsor confirms termination, stable `subjectId`, and effective timestamp.
2. **Event Ingestor:** authenticates source, deduplicates events, checks versions, rejects missing data and forged events.
3. **Policy/IGA:** determines access-stop rules, system scope, retention needs, owners, exception approvals, and emergency criteria.
4. **Orchestrator:** tracks per-target state, execution ordering, retries, and readback.
5. **Target Adapters:** IdP, SCIM, app APIs, token stores, or manual tasks.
6. **Reconciler:** reads effective permissions; detects direct grants, local accounts, live tokens, and desired–actual drift.
7. **Audit/Operations:** logs evidence and alerts when Leaver remains incomplete.

### 3.2. Notes on Revocation Ordering

For planned Leavers, inventory and handover can be prepared ahead of **effectiveAt**; do not prematurely lock accounts without authorization. For emergency Leavers, high-risk blocks (IdP login, VPN, personal tokens, privileged accounts) can execute in parallel per runbook and authority, followed by per-application verification until VERIFIED.

Task ordering must depend on **risk level, target capabilities, and business continuity needs**. Do not treat one fixed sequence as universal. In particular, already-issued unexpired tokens may still be accepted by resource servers even after the IdP disables the user.

## 4. Event, State, and Data Design

### 4.1. Leaver Envelope

~~~json
{
  "eventId": "HR-LEAVE-LAB-0101",
  "subjectId": "EMP-LAB-041",
  "eventType": "LEAVER",
  "sourceVersion": 27,
  "occurredAt": "2026-11-23T10:00:00+07:00",
  "effectiveAt": "2026-11-30T17:00:00+07:00",
  "mode": "PLANNED",
  "source": "demo-hris",
  "approvedBy": "HR-LAB-OWNER",
  "employmentStatus": "terminated"
}
~~~

This is a **lab-defined business schema**, not a standard SCIM payload. Source authenticity/authority must be verified appropriately for real connections; JSON fields like `source` or `approvedBy` alone **do not prove** trustworthiness.

### 4.2. Distinguishing Timestamps and Versions

| Field | Meaning | Failure Prevented |
| --- | --- | --- |
| **occurredAt** | When source recorded the change | Mistaking record creation for lock time |
| **effectiveAt** | When the business event takes effect | Locking too early or too late |
| **receivedAt** | When workflow received the event | Treating delayed webhook arrival as effective time |
| **verifiedAt** | When target readback confirmed outcome | Reporting completion upon sending API call |
| **sourceVersion** | Authoritative change order | Mover v26 re-granting access after Leaver v27 |
| **eventId** | Event ID for idempotency and auditing | Duplicate webhook creating duplicate tasks |

A departed employee being **rehired** requires **a new event/version and new verification policy**. Never permanently block all future Joiners simply due to a historical Leaver, while ensuring stale events never reactivate access accidentally.

### 4.3. Workflow and Per-Target States

| State | Meaning |
| --- | --- |
| **SCHEDULED** | Future effective event; validated and staged |
| **IN_PROGRESS** | Executing blocking and revocation steps |
| **PENDING_VERIFICATION** | Commands dispatched; effective state not yet read back |
| **PARTIAL** | Some targets succeeded, others failed/unknown/unfinished |
| **FAILED** | Error needing intervention/escalation, unrecoverable on current path |
| **COMPLETED** | All mandatory targets VERIFIED per criteria |
| **REJECTED/QUARANTINED** | Invalid event or insufficient basis to execute |
| **SUPERSEDED** | Event replaced by newer authoritative source state |

Never equate **API ACK/SUCCESS** with target **VERIFIED**. Manual tasks also require actual confirmation, not just closing a ticket.

### 4.4. Minimum Data per Target

~~~yaml
subjectId: EMP-LAB-041
targetSystem: crm-lab
targetAccountId: CRM-U-4481
revocationSurfaces:
  - account-active
  - group-membership
  - direct-acl
  - local-session
adapter: SCIM_AND_APP_API
owner: crm-application-owner
critical: true
desiredState: NO_INVALID_ACCESS
workflowStatus: PENDING_VERIFICATION
lastVerifiedAt: null
~~~

Each surface (account, group, direct ACL, session, credential) must be verified per target capability. A single `inactive` field is insufficient to represent all revocation surfaces.

## 5. Inventory: Knowing What to Revoke

Before executing, map **subjectId → every targetAccountId and access path**. Especially avoid using email or display name as join keys since they may change or be recycled.

| Surface | Grant Path | Revocation Action | Verification Method |
| --- | --- | --- | --- |
| IdP | Account, groups, MFA, IdP sessions | Disable user, handle in-scope sessions/refresh tokens | Read inactive account, verify new SSO login blocked |
| CRM SCIM | Active user, groups | SCIM disable and remove memberships as needed | GET User/Group and effective entitlements |
| CRM app ACL | Direct role or ACL | App API deletes direct grant | Read back ACL/role; test denied action |
| Finance | App account and roles | Disable app account / revoke roles via dedicated API | Read back user and roles |
| Code Hosting | Repo memberships, PAT, SSH | Revoke access, personal keys/tokens | Enumerate memberships and key/token statuses |
| VPN | Dedicated account/credential | Disable via API or admin action | Confirm from VPN system and block evidence |
| Workflow ownership | Dashboards, pipelines, repos, scheduled jobs | Transfer owner or replace personal credentials | New owner confirms, job runs cleanly |
| Retained data | Records, action history | Manage retention/deletion under separate policy | Retained records need no active account |

**Inventory exercise:** create a direct `customers:export` grant in CRM for Lan even after removing the `CRM-Exporters` group. When Leaver runs, verify both **groups and direct grants**; if the direct grant persists, the system has not reached desired state.

### 5.1. Service Accounts Owned by Departing Employees

Departing staff may have created or managed **service principals, bots, CI/CD pipelines, or workload identities**. Do not automatically delete production service accounts solely because the owner is a Leaver, as this can cause outages. Instead:

1. Reassign **business/technical owner** to a valid accountable person.
2. Inventory personal PATs, API keys, SSH keys, secrets, and trust relationships owned or known by Lan.
3. Migrate automation to **workload identity/managed identity/federation** with least privilege where feasible.
4. Revoke old personal credentials and rotate shared secrets when required by policy or risk.
5. Verify pipelines continue running cleanly without the Leaver's personal access paths.

If credential compromise is suspected or an emergency event occurs, prioritize risk-based containment and coordinated recovery over keeping risky tokens alive to avoid disruption.

## 6. Lab Preparation and Initial State Setup

You can build this lab using **Java 17+** and in-memory adapters. Simulation teaches orchestration without needing live system access. When moving to real platforms, replace mocks with adapters conforming to each service's API, authorization, and limits.

### 6.1. Fixture: One Identity with Multiple Access Paths

~~~yaml
identity:
  subjectId: EMP-LAB-041
  department: Support
  employmentStatus: active
  sourceVersion: 26

targets:
  - name: idp
    accountActive: true
    idpSessionActive: true
  - name: crm-scim
    accountActive: true
    groups: [Support-Agent]
  - name: crm-direct-acl
    entitlements: [customers:export]
  - name: finance
    accountActive: true
    roles: [Finance-Viewer]
  - name: code-hosting
    memberships: [repo-team]
    credentials: [PAT-LAB-01, SSH-LAB-01]
  - name: vpn
    localAccountActive: true
~~~

Values are dummy data only. **Never use real tokens** in fixtures, logs, or documentation.

### 6.2. Behaviors the Lab Must Observe

- **Before Leaver:** every target shows active account, group, ACL, or token.
- **First run:** IdP, CRM, Finance, Code Hosting succeed, while VPN intentionally fails once.
- **First run verdict:** **PARTIAL**, not COMPLETED; VPN recorded as unverified.
- **Re-run same event:** completed targets do not re-grant permissions; VPN is retried, read back, and marked VERIFIED.
- **Verdict after retry:** **COMPLETED** once all mandatory targets confirm access removal.
- **Stale Mover event:** must not re-grant access when latest source confirms Leaver.

### 6.3. Explicit Assumptions

The lab intentionally uses a simplified model to make state observable. In reality, **disabling an account**, **removing roles/ACLs**, **revoking tokens**, and **killing sessions** are often separate APIs with distinct latencies and semantics. Each mock target represents **one verified revocation surface**; a single "CRM" mock target cannot prove all CRM sessions are dead unless sessions are modeled separately.

For clarity, create independent targets for **IdP account**, **CRM account**, **CRM direct ACL**, **Finance role**, **PAT**, and **VPN**. When adding readback for a new surface, add a corresponding target.

## 7. Implementing the In-Memory Java 17 Orchestrator

The code below is a **complete Java program saveable as `LeaverLab.java`** for study. It intentionally makes no real external calls. Each `MockTarget` represents **one access path** and tracks an active flag. The orchestrator returns COMPLETED only when every path is verified **blocked** after readback.

### 7.1. Data Structures, Adapters, and Workflow

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.HashSet;

public class LeaverLab {

    enum HrState { ACTIVE, TERMINATED }

    record LeaverEvent(
            String eventId,
            String subjectId,
            long sourceVersion,
            Instant effectiveAt,
            boolean emergency
    ) {}

    record SourceSnapshot(long version, HrState state) {}

    interface Target {
        String name();
        void revoke(String subjectId);
        boolean accessBlocked(String subjectId);
    }

    static final class MockTarget implements Target {
        private final String name;
        private final Set<String> activeSubjects = new HashSet<>();
        private boolean failNext;

        MockTarget(String name, String subjectId) {
            this.name = name;
            activeSubjects.add(subjectId);
        }

        MockTarget failOnce() {
            failNext = true;
            return this;
        }

        @Override
        public String name() {
            return name;
        }

        @Override
        public void revoke(String subjectId) {
            if (failNext) {
                failNext = false;
                throw new IllegalStateException("Simulated connector timeout");
            }
            activeSubjects.remove(subjectId);
        }

        @Override
        public boolean accessBlocked(String subjectId) {
            return !activeSubjects.contains(subjectId);
        }
    }

    static final class OffboardingService {
        private final Map<String, SourceSnapshot> source;
        private final List<Target> targets;
        private final Clock clock;

        // Processed records to detect eventId reuse with altered data.
        private final Map<String, LeaverEvent> acceptedEvents = new HashMap<>();
        private final Map<String, String> workflowStatus = new HashMap<>();
        private final Map<String, Map<String, String>> targetStatus =
                new HashMap<>();

        OffboardingService(
                Map<String, SourceSnapshot> source,
                List<Target> targets,
                Clock clock
        ) {
            this.source = source;
            this.targets = new ArrayList<>(targets);
            this.clock = clock;
        }

        String handle(LeaverEvent event) {
            Objects.requireNonNull(event);
            if (event.eventId() == null || event.eventId().isBlank()
                    || event.subjectId() == null || event.subjectId().isBlank()
                    || event.effectiveAt() == null) {
                return "QUARANTINED";
            }

            LeaverEvent previous =
                    acceptedEvents.putIfAbsent(event.eventId(), event);
            if (previous != null && !previous.equals(event)) {
                return "QUARANTINED"; // Same eventId with different payload.
            }

            // All decisions must rely on the latest authoritative source state.
            SourceSnapshot latest = source.get(event.subjectId());
            if (latest == null || latest.version() < event.sourceVersion()) {
                return "QUARANTINED";
            }
            if (latest.state() != HrState.TERMINATED) {
                return "SUPERSEDED"; // E.g., employee was rehired.
            }
            if (!event.emergency()
                    && clock.instant().isBefore(event.effectiveAt())) {
                return "SCHEDULED";
            }

            if ("COMPLETED".equals(workflowStatus.get(event.eventId()))) {
                return "COMPLETED";
            }

            Map<String, String> results = targetStatus.computeIfAbsent(
                    event.eventId(), ignored -> new LinkedHashMap<>()
            );

            for (Target target : targets) {
                try {
                    // Each adapter drives target to desired state;
                    // never add permissions on retry.
                    if (!target.accessBlocked(event.subjectId())) {
                        target.revoke(event.subjectId());
                    }
                    boolean verified = target.accessBlocked(event.subjectId());
                    results.put(target.name(),
                            verified ? "VERIFIED" : "UNKNOWN");
                } catch (RuntimeException connectorError) {
                    results.put(target.name(), "FAILED");
                }
            }

            boolean allVerified = targets.stream().allMatch(t ->
                    "VERIFIED".equals(results.get(t.name()))
            );
            String status = allVerified ? "COMPLETED" : "PARTIAL";
            workflowStatus.put(event.eventId(), status);
            return status;
        }

        Map<String, String> targetResults(String eventId) {
            return Map.copyOf(targetStatus.getOrDefault(
                    eventId, Map.of()
            ));
        }
    }

    public static void main(String[] args) {
        String subject = "EMP-LAB-041";
        LeaverEvent event = new LeaverEvent(
                "HR-LEAVE-LAB-0101",
                subject,
                27L,
                Instant.parse("2026-11-30T10:00:00Z"),
                false
        );

        Map<String, SourceSnapshot> authoritative = Map.of(
                subject, new SourceSnapshot(27L, HrState.TERMINATED)
        );

        List<Target> targets = List.of(
                new MockTarget("idp-account", subject),
                new MockTarget("idp-session", subject),
                new MockTarget("crm-scim-account", subject),
                new MockTarget("crm-direct-acl", subject),
                new MockTarget("finance-role", subject),
                new MockTarget("code-hosting-PAT", subject),
                new MockTarget("vpn-local", subject).failOnce()
        );

        Clock clock = Clock.fixed(
                Instant.parse("2026-11-30T10:01:00Z"),
                ZoneOffset.UTC
        );

        OffboardingService service =
                new OffboardingService(authoritative, targets, clock);

        System.out.println("First  = " + service.handle(event));
        System.out.println("Targets= " + service.targetResults(event.eventId()));

        System.out.println("Retry  = " + service.handle(event));
        System.out.println("Targets= " + service.targetResults(event.eventId()));

        System.out.println("Replay = " + service.handle(event));
    }
}
~~~

### 7.2. Expected Output

~~~text
First  = PARTIAL
Targets= {... vpn-local=FAILED, idp-account=VERIFIED, ...}
Retry  = COMPLETED
Targets= {... vpn-local=VERIFIED, idp-account=VERIFIED, ...}
Replay = COMPLETED
~~~

Map entry ordering may vary by display and JDK; what matters is **state**. The mock uses a fixed Clock to simulate after **17:00 +07:00**; in another test case, set Clock prior to that time to verify **SCHEDULED**.

### 7.3. What the Sample Code Proves and Does Not Prove

**Demonstrated:**

- Re-running the same event causes no grants; blocked surfaces are read back.
- Failure in one target does not roll back completed targets.
- Overall workflow is **PARTIAL** while any target is unverified; retrying transitions to **COMPLETED**.
- Latest source state governs continuing offboarding, checking `sourceVersion`.
- Each access path has its own target instead of assuming "IdP locked = all access gone."

**Not yet a production implementation:**

- No durable database, message queue, transaction/outbox, or concurrency locks.
- No HR event source authentication/authorization; the lab's `emergency` boolean is not proof of emergency approval.
- No real SCIM/HTTP, OIDC/SAML, real timeouts, delayed readbacks, secret rotation, or rate limits.
- No durable audit trail or backoff/escalation retry policy.
- Does not verify exact access-token expiration at a resource server.
- Does not handle concurrent login races, rehires, or competing update events automatically.

In production, persist event records and target states **durably**, enforce `eventId` uniqueness, serialize concurrency per `subjectId`, and enforce **write-time version checks** so stale jobs cannot re-grant access.

### 7.4. Code Extension Exercises

1. Add a **crm-app-session** target that can only be revoked via a separate verification step.
2. Make **crm-direct-acl** fail twice; add attempt counters and bounded retry schedules.
3. Add an **UNKNOWN** state when readback fails to return a result, distinct from sending a command successfully.
4. Add a version-checked **MOVER** handler; prove Mover v26 cannot grant Finance roles when source is already **LEAVER v27**.
5. Save before/after target state snapshots and generate a **desired/actual** diff report.
6. Add owners and remediation due dates for FAILED targets.

No connections to real services are required to complete these extensions.

## 8. Designing Real Adapters: IdP, SCIM, API, Credentials, and Manual Tasks

After understanding the simulation, write an **adapter contract** for each target system. Never conflate "sent revoke command" with "verified access removed." Each adapter should document at least **identity mapping, operation, response, readback, and possible errors**.

### 8.1. IdP: Disabling Identity and Sessions

Product-dependent operations may include:

1. Look up user via **mapped ID from `subjectId`**, not solely email.
2. Disable account or block login state.
3. Revoke IdP-managed sessions/refresh tokens if supported.
4. Read back user state; verify a new SSO login is denied in an authorized test environment.
5. Record timestamp, correlation ID, and session/token paths **outside IdP control**.

Never assume the IdP has an API to kill every SaaS session. OIDC, SAML, and applications may maintain independent sessions; disabling the identity only enforces controls that actually consult the IdP.

### 8.2. CRM SCIM: Updating User Status

For apps supporting **SCIM 2.0**, an adapter may request updating the User's **active** attribute with an equivalent PATCH:

~~~http
PATCH /scim/v2/Users/CRM-U-4481 HTTP/1.1
Content-Type: application/scim+json
Authorization: Bearer <SCIM_CONNECTOR_CREDENTIAL>

{
  "schemas": [
    "urn:ietf:params:scim:api:messages:2.0:PatchOp"
  ],
  "Operations": [
    {
      "op": "replace",
      "path": "active",
      "value": false
    }
  ]
}
~~~

This illustrates **PatchOp syntax**, not advice to paste directly into production. Credential placeholders are not secrets. In real deployments, endpoints, auth methods, account IDs, quotas, errors, and `active=false` semantics must follow the app's documentation.

**Minimum readback:**

~~~http
GET /scim/v2/Users/CRM-U-4481 HTTP/1.1
Authorization: Bearer <SCIM_CONNECTOR_CREDENTIAL>
~~~

Inspect the returned `active` status, but **do not stop there**. If the app also holds direct ACLs or independent tokens, additional APIs or verification tasks are required. Some apps process updates asynchronously, so a PATCH success response does not prove access disappeared immediately.

### 8.3. App Entitlements: Handling Direct Grants

For directly granted `customers:export` in CRM, the adapter must:

- Enumerate **effective entitlements** and grant sources (group, role, direct ACL) if provided by the app.
- Remove Lan's direct grant without accidentally removing another group's access.
- Read back ACLs and test `customers:export` capability in a test context.
- If export access still comes from another group, remove that invalid grant path too.

**Test case:** after removing `CRM-Exporters` group while the direct grant remains, the system must return **NOT_VERIFIED/PARTIAL**. Only after removing the direct grant and confirming export denial is this surface VERIFIED.

### 8.4. Finance API: Non-SCIM App

If Finance exposes a custom API:

~~~text
findAccount(subjectId) -> financeUserId
disableAccount(financeUserId) -> operationId
revokeRole(financeUserId, roleId) -> operationId
readAccount(financeUserId) -> active/state
listRoles(financeUserId) -> actualRoles
~~~

These methods are **pseudocode contracts**. When implementing in production, handle ID mappings and service credential authorization; never let users pass another person's ID to strip roles.

If Finance only supports manual admin actions, replace the automated adapter with a task carrying **owner, deadline, instructions, protected evidence screenshots/logs**, and confirmation step. Never mark VERIFIED simply because a ticket was assigned.

### 8.5. Code Hosting: PATs, SSH Keys, OAuth Grants, and Automation

Inventory Lan's credentials and each type's revocation method:

| Access Path | Result to Verify | Pitfall |
| --- | --- | --- |
| Repo membership | Lan has no collaborator/team role left | Private repos or other groups still grant access |
| Personal Access Token (PAT) | PAT revoked, no longer usable | PAT keeps working despite disabled SSO user if platform allows |
| SSH key | Key is no longer authorized | Authorized keys living independently on servers/repos |
| OAuth app grant | Related third-party app grants handled | Removing roles leaves standalone OAuth grant intact |
| Pipeline using PAT | Migrated to workload credential or safely halted | Abruptly cutting PAT can break critical jobs |

If token compromise is suspected, prioritize blocking risky paths per procedure; for planned handovers, prepare workload credentials beforehand and revoke personal PATs on schedule. Both cases require owners and evidence.

### 8.6. Sessions and Access Tokens: Verifying Exact Boundaries

An app session does not necessarily end when the IdP disables a user. With issued **self-contained access tokens**, resource servers may keep accepting them until expiry unless fresh checks or revocation exist. Architectural options include:

- Revoke sessions at the target system, if an API exists.
- Revoke refresh tokens so no new access tokens can be minted.
- Use introspection/deny-lists or resource-server policy checks where supported.
- Set short TTLs and bound residual validity windows by risk.
- Block at gateways/access edges for authorized emergency containment.

**Do not promise instant revocation where unsupported.** Record **UNKNOWN/IN_PROGRESS**, remaining risk window, and active mitigations; measure when readback actually confirms access stopped.

## 9. Handling Events, Timing, and Race Conditions

### 9.1. Planned Leaver

With `effectiveAt=2026-11-30 17:00 +07:00`:

| Milestone | Actions Permitted | Pitfalls to Avoid |
| --- | --- | --- |
| Before 17:00 | Verify HR event, inventory accounts/credentials, handover owners, stage jobs | Disabling early without authorization |
| At effective time | Begin login blocks and revocations per runbook | Using local clock without timezone, unmonitored delays |
| After dispatching commands | Read back each target state, handle unfinished apps | Reporting COMPLETED from API ACK alone |
| Post-reconciliation | Close event or keep owned exceptions | Hiding UNKNOWN or FAILED targets |

Scheduled tasks must survive restarts. If an event arrives **after `effectiveAt`**, process per policy with appropriate priority rather than waiting another cycle indefinitely.

### 9.2. Emergency Leaver

Scenario: HR/Security issues a valid directive to lock Lan **immediately** for verified reasons. The orchestrator must:

1. Authenticate the requester and authority per runbook; never trust an unauthenticated `emergency=true` flag.
2. Identify rapid blocks for high-risk paths: IdP, VPN, admin accounts, related API keys/PATs.
3. Run tasks in parallel where possible, logging each target's block timestamp.
4. Immediately report unreachable targets; maintain compensating controls if available.
5. Continue readback and post-verification; never confuse "attempted revocation" with "confirmed blocked."

In the lab, `emergency` is assumed externally verified. In production designs, require a dedicated **authorization decision** object with decision, approver, timestamp, and audit log.

### 9.3. Stale Mover Arriving After Leaver

~~~text
16:55  HR emits MOVER v26: grant Finance-Viewer role
16:57  Mover v26 job times out at Finance
17:00  HR emits LEAVER v27 for same subjectId
17:01  Leaver v27 revokes roles and disables accounts
17:02  Mover v26 job retries
~~~

If job v26 blindly calls **grant Finance-Viewer**, permissions can resurrect after Leaver. Require:

- Checking **sourceVersion and latest source state** before every grant or retry.
- Never executing grants based on a superseded event.
- Per-`subjectId` concurrency control, conditional updates, or serialized orchestration where appropriate.
- Post-parallel-job state reconciliation, because checking version too early can still race between check and apply.
- Full effective-permission reconciliation after Leaver.

### 9.4. Stale Leaver Arriving After a Rehire Event

Someone previously departed receives a verified new Joiner with a **higher sourceVersion**. A late stale Leaver event must not arbitrarily lock the reactivated identity. Never apply an absolute rule like "once Leaver, never active again"; evaluate **latest state, `effectiveAt`, version, and identity reactivation workflow**. If source data conflicts or looks suspicious, quarantine for verification.

### 9.5. Idempotency and Retries

Design revocation commands around **target desired state**, not call counts:

~~~text
BAD:
  deleteUser(); throwErrorIfAlreadyDeleted()

BETTER:
  if account exists and still grants invalid access:
      disableOrRevoke(account)
  verifyNoInvalidAccess()
~~~

Even "ensure account disabled" must handle timeouts: the command may have succeeded while the response dropped. On retry, **read back state first** to avoid false errors or unintended side effects.

Example classification:

| Case | Appropriate Action |
| --- | --- |
| `429` / rate limit | Bounded retry with backoff honoring API retry headers |
| Timeout / network drop | Read back where possible; safe retry toward desired state |
| User not found | Verify mapping and expectations; may already be disabled/deleted or mis-mapped |
| `403` from missing connector privilege | Escalate connector/config permissions, don't grant broad admin blindly |
| HR event bad ID/source | Quarantine, don't alter another account by guessing |
| SCIM returns OK yet app stays active | PENDING_VERIFICATION, inspect async behavior and readback |
| Overdue manual task | Escalate to app owner, report risk, keep status open |

Do not rely solely on HTTP codes; verify actual error behavior and API contracts at each real target.

## 10. Project Test Matrix

Prepare dummy data and execute the scenarios below. Record **Expected, Actual, PASS/FAIL, evidence reference**, and post-run effective permission state. Cases are organized for clear acceptance.

| ID | Data / Scenario | Expected Result |
| --- | --- | --- |
| **LV-01** | Planned Leaver before `effectiveAt` | SCHEDULED, no unauthorized early block |
| **LV-02** | At `effectiveAt`, all adapters succeed | All targets VERIFIED, workflow COMPLETED |
| **LV-03** | Leaver event sent twice | Consistent outcome, no erroneous side effects |
| **LV-04** | Same `eventId` with different payload | Quarantined / conflicting data rejected |
| **LV-05** | Untrusted HR source or bad signature | Not executed; reason/alert logged |
| **LV-06** | Missing `subjectId` or user mapping | No blind mutation; verification requested |
| **LV-07** | CRM app times out once | PARTIAL, controlled retry, readback after retry |
| **LV-08** | SCIM returns ACK yet app stays active | PENDING_VERIFICATION, not COMPLETED |
| **LV-09** | IdP disabled, Finance retains role | PARTIAL; continue revoking in Finance |
| **LV-10** | CRM Group removed, direct ACL remains | Residual access detected and ACL removed |
| **LV-11** | Personal PAT still calls API | Do not mark Leaver complete, revoke PAT |
| **LV-12** | Stale app session remains valid | Record block timing/controls per app capability |
| **LV-13** | VPN only supports manual admin action | Task, owner, and readback evidence recorded |
| **LV-14** | Legacy app owner unresponsive | Escalated, overdue exception not hidden |
| **LV-15** | Mover v26 replays after Leaver v27 | Does not re-grant permissions or restore accounts |
| **LV-16** | Stale Leaver v27 arrives after rehire v28 | Does not wrongly lock valid identity |
| **LV-17** | Authorized emergency Leaver | High-risk paths blocked first, audited |
| **LV-18** | Client spoofs emergency Leaver | Rejected for lack of authority |
| **LV-19** | Account already inactive beforehand | Idempotent revoke, access verified gone |
| **LV-20** | Repo ownership not yet handed over | Task/owner assigned; no indefinite access retained |
| **LV-21** | Pipeline uses departed user's PAT | Migrated to workload credential, PAT revoked |
| **LV-22** | Concurrent retry jobs | Does not overwrite newer state; readback performed |
| **LV-23** | ABAC attribute stays active at an app | Drift detected and blocked per policy |
| **LV-24** | Local account exists outside SSO | Inventoried and local login path revoked |
| **LV-25** | All targets VERIFIED | Audit has event, actions, `verifiedAt`, zero open exceptions |

### 10.1. Sample Test Report

~~~yaml
testCase: LV-07
eventId: HR-LEAVE-LAB-0101
subjectId: EMP-LAB-041
target: crm-lab
input: "SCIM connector fails once"
expectedFirst: PARTIAL
actualFirst: PARTIAL
expectedAfterRetry: COMPLETED
actualAfterRetry: COMPLETED
verification:
  account: inactive
  directAcl: no-invalid-grant
  token: no-valid-personal-token
result: PASS
evidenceRef: "lab://evidence/LV-07"
~~~

This is an **illustrative dummy result**, not proof of execution. Learners must replace **actual** with observed output; if tokens or sessions could not be checked, mark **UNKNOWN/PENDING** rather than PASS.

## 11. Runbook: Handling Persistent Access When Systems Fail

A good hands-on project specifies **what on-call engineers must do** when workflows cannot self-complete. A runbook must explain states, risks, containment, owners, readback, and evidence rather than just saying "retry."

### 11.1. Standard Priority Procedure

1. **Acknowledge alert:** gather `eventId`, `subjectId`, target system, required revocation time, last error, and verified state.
2. **Assess risk:** production admin, finance, customer data, or standalone credentials usually take priority over low-sensitivity read access.
3. **Verify source:** did HRIS/sponsor confirm exact Leaver, version, and effective time? Avoid locking the wrong person.
4. **Authorized containment:** block available paths like IdP, VPN, gateway, keys/tokens; never assume authority to touch every target arbitrarily.
5. **Investigate root cause:** API failure, bad account mapping, live token, stale policy, or unassigned manual task?
6. **Remediation:** safe retry or approved runbook workarounds, without granting overly broad permissions to connectors.
7. **Verification:** read back accounts, groups, ACLs, sessions, and credentials across affected surfaces.
8. **Closure:** close only with full evidence; otherwise keep open exception with owner, deadline, and mitigations.

### 11.2. Example: CRM Offline at Leaver Effective Time

**17:00:** HR event becomes effective. IdP and Finance confirm inactive, but CRM connector times out.

**17:01:** Workflow records CRM=FAILED/UNKNOWN, overall=PARTIAL. Alert includes `subjectId`, `eventId`, timestamp, error class, and risk tier, **with no access tokens or passwords**.

**17:03:** App owner confirms CRM is offline. IAM/Security evaluates temporary gateway blocks or other authorized login controls; explicitly documents limits (e.g., previously issued app sessions may still work).

**17:10:** CRM recovers. Connector reads back account first to avoid duplicate changes, disables user and removes direct ACLs, then reads back user/groups/ACLs. Independent sessions or PATs are handled per app capability.

**17:12:** All mandatory paths VERIFIED; actual `verifiedAt` recorded for CRM. Never backdate CRM's block time to **17:00** without evidence from that timestamp.

Timestamps above are a **hypothetical scenario**, not standard SLAs. SLAs and escalation paths depend on sensitivity, operational agreements, and technical capabilities.

### 11.3. Quick Troubleshooting Table

| Symptom | Hypothesis | Verification | Remediation |
| --- | --- | --- | --- |
| IdP inactive but CRM still logs in | Separate local app session/credential alive | Inspect app login path, sessions, tokens | Revoke at app or contain per policy |
| SCIM PATCH succeeds yet user active | Async processing, wrong mapping, or app ignored | SCIM GET and app status | Check mapping, retry/owner |
| Group deleted yet export remains | Direct ACL, other group, token scope | List effective grants | Remove every invalid path |
| PAT works while account disabled | Token independent of SSO | Token inventory / authorized endpoint test | Revoke/rotate, replace with workload credential |
| VPN lacks SCIM | No automation channel | App owner checks local account | Manual task + readback |
| Mover job re-grants role | Stale event retried without version check | `sourceVersion` logs, target state | Block stale grant, re-revoke, fix orchestration |
| Cannot verify account | Target offline or API lacks readback | Owner documents limitation | Keep UNKNOWN, confirmed alternate evidence |
| Service principal lacks owner | Employee left before workload handover | Workload, secret, and usage inventory | Assign new owner, review scope/credentials |

### 11.4. Sample Exception Ticket

~~~yaml
exceptionId: OFFBOARD-LAB-EX-003
eventId: HR-LEAVE-LAB-0101
subjectId: EMP-LAB-041
targetSystem: crm-lab
issue: "SCIM readback unavailable"
riskClass: HIGH
workflowStatus: PARTIAL
containment: "SSO disabled; independent app session not yet verified"
owner: crm-application-owner
escalationOwner: security-on-call
nextAction: "Verify app session and direct ACL when API returns"
dueAt: "2026-11-30T17:30:00+07:00"
verifiedAt: null
~~~

An exception does not make residual access legitimate. It is a **transparent discrepancy record** ensuring accountability until resolved.

## 12. Audit Trail and Verification Reporting

Offboarding outcomes must be traceable across the chain:

**Leaver Source → Authority Check → Decision & Scope → Dispatched Commands → Target Results → Readback → Exceptions → Closure Confirmation.**

### 12.1. Suggested Audit Fields

| Field | Explanation |
| --- | --- |
| **eventId** | HR/sponsor event ID |
| **subjectId** | Immutable identity of departing user |
| **source, sourceVersion** | Authoritative source and current version |
| **mode, effectiveAt** | Planned vs. emergency, target block timestamp |
| **workflowId, correlationId** | Links all actions in the same workflow |
| **policyVersion, approvalRef** | Decision basis and authority |
| **targetSystem, targetAccountId** | Exact account to revoke |
| **requestedAction, adapterResult** | What was requested and API response |
| **actualState, verifiedAt** | Actual readback state and confirmation timestamp |
| **exceptionId, owner, dueAt** | Unmet parts, owner, and deadline |
| **completedAt** | When whole workflow met completion criteria |

### 12.2. Sample Record After Leaver Completion

~~~json
{
  "workflowId": "OFFBOARD-LAB-0101",
  "eventId": "HR-LEAVE-LAB-0101",
  "subjectId": "EMP-LAB-041",
  "effectiveAt": "2026-11-30T17:00:00+07:00",
  "status": "COMPLETED",
  "targets": [
    {
      "system": "idp",
      "status": "VERIFIED",
      "actual": "disabled",
      "verifiedAt": "2026-11-30T17:00:30+07:00"
    },
    {
      "system": "crm",
      "status": "VERIFIED",
      "actual": "inactive; no-invalid-grants",
      "verifiedAt": "2026-11-30T17:12:00+07:00"
    },
    {
      "system": "finance",
      "status": "VERIFIED",
      "actual": "disabled",
      "verifiedAt": "2026-11-30T17:01:15+07:00"
    },
    {
      "system": "code-hosting",
      "status": "VERIFIED",
      "actual": "no-personal-PAT-or-membership",
      "verifiedAt": "2026-11-30T17:05:00+07:00"
    },
    {
      "system": "vpn",
      "status": "VERIFIED",
      "actual": "disabled",
      "verifiedAt": "2026-11-30T17:06:00+07:00"
    }
  ],
  "openExceptions": [],
  "completedAt": "2026-11-30T17:12:00+07:00"
}
~~~

This is a **hypothetical post-verification record**. In practice, also capture in-scope session/token paths, evidence links, and owner handover state. Never collapse multiple unchecked paths under one "disabled" label to make reports look clean.

### 12.3. Metrics Derived from Readback Data

| Metric | Formula / Meaning |
| --- | --- |
| **Leaver revocation latency** | `verifiedAt` of last mandatory target minus required revocation time |
| **Critical target latency** | `verifiedAt` of each sensitive system minus `effectiveAt` |
| **Partial completion rate** | PARTIAL/FAILED Leaver workflows divided by total in-scope workflows |
| **Residual access count** | Accounts, ACLs, keys, or tokens still usable without basis |
| **Orphan account count** | Accounts unmapped to a valid subject/workload or owner |
| **Token revocation coverage** | Share of in-scope token paths verifiable for revocation |
| **Reconciliation coverage** | Share of apps with actual entitlement/account readback |
| **Exception overdue count** | Open exceptions past risk-based deadlines |
| **Regrant-after-leaver incidents** | Erroneous grants executed after termination state |

If a target's access removal is unverified, do not use command-dispatch time as `verifiedAt`. For PARTIAL workflows, report **open/unknown latency** rather than a fake success number.

### 12.4. Securing Evidence

- Never log passwords, private keys, raw PATs, access tokens, or refresh tokens into audit trails.
- Protect logs against unauthorized modification, restrict read access, and enforce retention policies.
- Store only identifiers needed for traceability; avoid spreading unnecessary personal data.
- Separate audit read privileges from account-modification privileges where SoD requires.
- For manual verification evidence, use authorized collection methods avoiding sensitive data in screenshots or tickets.

## 13. Risk Assessment: When One Common Flow Does Not Fit

Certain cases alter task ordering and urgency:

### 13.1. Planned Departure

Allows time to prepare handover, transfer ownership, swap automation credentials, and test before the effective timestamp. Avoid prematurely locking accounts while legitimate duties remain.

### 13.2. Authorized Emergency Termination

Prioritize rapid containment and immediately executable actions. If an app is offline, apply alternate runbook controls while explicitly documenting **which paths remain unverified**. PARTIAL status is critical operational information, not a reason to skip process.

### 13.3. Privileged Users

A Leaver holding cloud, database, or finance admin roles may require PAM/JIT cleanup, secret rotation, break-glass review, session termination, and direct-grant audits. Simply removing baseline employee roles is insufficient.

### 13.4. Contractors and External Accounts

Termination may come from **contract end dates** or sponsor decisions. Reconcile guest users, external groups, share links, and per-tenant rights. If a contract is validly extended, verify the latest event before mistakenly revoking access.

### 13.5. Workloads Tied to Individuals

When an owner leaves, distinguish **personal identities to revoke** from **machine identities still serving business workflows**. Controlled owner and credential migration does not mean keeping a Leaver's personal PAT indefinitely.

### 13.6. Apps Without Instant Revocation

Technical limits may leave access tokens valid until TTL expires. Document remaining window, mitigations, and authorized risk acceptance. Never claim instant revocation while resource servers still accept tokens.

## 14. Project Self-Assessment Rubric

Score **0–3** per criterion: **0 = missing**, **1 = described only**, **2 = implemented with gaps/missing verification**, **3 = implemented, negative-tested, and fully evidenced**.

| Criterion | How to Earn 3 Points |
| --- | --- |
| **Source and timing** | Events carry source, ID, version, `effectiveAt`; planned and emergency flows verified |
| **Access inventory** | Covers IdP, apps, ACLs, local logins, sessions, tokens, workload owners in scope |
| **Desired state** | Clear target permissions, no arbitrary data deletion, handover included |
| **Automation** | Idempotent adapters, per-target states, controlled retries |
| **Readback** | Actually verifies accounts/entitlements/sessions/tokens per target capability |
| **Partial failures** | Offline target yields PARTIAL, owner tracks it, no false reporting |
| **Anti-regrant** | Stale Movers, duplicate events, rehires, and races check versions |
| **Residual access** | Direct ACLs, PATs, and local accounts detected, remediated, verified |
| **Auditing** | Traceable source → decision → command → readback → conclusion |
| **Runbook** | Includes containment, escalation, deadlines, verification, and closure |
| **Data and security** | Lab uses dummy data, leaks no tokens, minimally scoped logs |
| **Handover docs** | Others can build fixtures and reproduce tests |

Illustrative max score is **36 points**; this is not a professional certification. Most important is clearly stating **what was proven** and **what could not be verified**.

### 14.1. Final Acceptance Checklist

- [ ] Leaver event has `subjectId`, `eventId`, version, `effectiveAt`, and is verified from a trusted source.
- [ ] Target inventory covers in-scope accounts, groups, direct ACLs, sessions, tokens, VPN, and local app logins.
- [ ] Policy defines block timing and separates planned departures from emergencies.
- [ ] IdP disabled with evidence of blocked new SSO logins.
- [ ] SCIM/API apps updated and actual states read back.
- [ ] Direct grants removed; tests confirm sensitive actions are denied.
- [ ] PATs/API keys/SSH keys and related sessions handled or transparently recorded as exceptions.
- [ ] Legacy/manual targets have owners, deadlines, and confirmation steps.
- [ ] Workflow never turns ACK into VERIFIED without readback.
- [ ] Duplicate events produce no erroneous side effects.
- [ ] Stale Mover cannot re-grant permissions after a newer Leaver.
- [ ] Events arriving after a rehire follow latest authoritative state.
- [ ] One failing target yields overall PARTIAL; retry and escalation verified.
- [ ] Workloads/service accounts have valid owners and old personal credentials reviewed.
- [ ] Evidence captures `effectiveAt`, `verifiedAt`, per-target status, and exceptions.
- [ ] Zero real data, systems, or credentials used outside authorized scope.

## 15. Discussion Exercises and Solutions

### Exercise A — "Done" Yet Direct ACL Remains

**Context:** Lan's Leaver completed IdP disablement and SCIM CRM User inactivation. The app owner discovers a direct `customers:export` ACL still exists.

**Question:** Can the workflow close? What must be added?

**Guidance:** Not all surfaces can be considered VERIFIED. Determine via which paths the app might still allow actions; remove the direct ACL, verify effective permissions, and record the outcome. Even if an inactive account blocks actions through verified controls, document the ACL path and policy remediation so permissions do not resurrect on rehire.

### Exercise B — Grant Job Sent Before Yet Completes After Leaver

**Context:** Mover v26 sent a Finance grant command at 16:59, Finance server applied it at 17:02, while Leaver v27 ran at 17:00.

**Question:** Is checking `sourceVersion` when sending the Mover command enough?

**Guidance:** No. This is a race between check and apply. Use orchestration/conditional updates, monitor in-flight jobs, and **reconcile after Leaver** to ensure target access stays inactive. Cancelling old jobs or issuing extra revocations may be required.

### Exercise C — PAT in a Pipeline

**Context:** A nightly data-reconciliation pipeline uses Lan's PAT. Lan leaves at 17:00.

**Question:** How do you revoke personal access without leaving the pipeline unowned?

**Guidance:** Ahead of the deadline if possible, transfer ownership, deploy least-privilege workload credentials, test the pipeline on the new path, revoke the personal PAT on schedule, and record evidence. If the PAT is high-risk/emergency, containment may come first while ops restores functionality.

### Exercise D — Leaver Then Rehire

**Context:** HR sends Leaver v27, then HR verifies rehire v28. A duplicate copy of Leaver v27 arrives late.

**Question:** What data prevents the system from wrongly locking the employee?

**Guidance:** Latest authoritative source state, `sourceVersion`, effective time, subject/account mappings, and reactivation policy. Drop or quarantine superseded stale events and audit the decision.

### Exercise E — Cannot Read Back VPN State

**Context:** An administrator confirms disabling VPN via ticket, but no API exists to inspect the account.

**Question:** How can VERIFIED be reported?

**Guidance:** Design an accountable alternate verification method (e.g., authorized admin console state confirmation, action log, or controlled test). Document evidence limitations. Never turn "ticket assigned" into VERIFIED without execution evidence.

## 16. Project Summary and Next Steps

The most important deliverable of **Revoke on Leaver** is not how many APIs were called, but **the map of actually blocked access paths and verifiable evidence**. A trustworthy Leaver links:

**Verified source event → Effective timestamp → Account/credential inventory → Per-target revocation → Effective access readback → Owned exceptions → Audit and verdict.**

Key takeaways from the project:

- **IdP/SSO** governs federated authentication; it does not by default control every app's independent sessions or PATs.
- **SCIM/API** synchronizes Users/Groups/accounts; disablement semantics and session/token revocation vary by product.
- **RBAC/ABAC, ACLs, and direct grants** can create multiple paths to the same permission, requiring **effective access** readback.
- **Joiner–Mover–Leaver** is a continuous chain: stale jobs, late events, and rehires must follow latest authoritative state.
- **Service accounts** have separate lifecycles; an author's departure does not mean deleting active needed workloads.
- **Auditing and reconciliation** prove outcomes occurred; PARTIAL/UNKNOWN are valid statuses when completion cannot yet be proven.

**Next step:** replace mock adapters with an authorized test environment featuring an IdP and SCIM-capable app, add trusted event sources, durable state storage, retry queues, a policy engine, cross-tenant tests, and residual access dashboards. Deploy to production only with change approvals, connector least privilege, recovery testing, and operational runbooks.

When you can simulate **a planned Leaver, an emergency Leaver, a failing connector, a live PAT, and a late stale Mover**, while explaining actual states after each step, you have moved from understanding IAM lifecycle concepts to **designing and verifying a controlled revocation flow**.
