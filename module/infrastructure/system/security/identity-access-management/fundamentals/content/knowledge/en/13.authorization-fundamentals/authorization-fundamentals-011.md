# Need to Know — Access Only Information Required for the Task

## 1. What problem does need to know solve?

A customer support agent may need to view a learner's login status to resolve a help request. That does not mean the agent needs to view all submissions, payment history, or private messages of the learner. Same person, same authenticated account, yet each task creates a different required information scope.

**Need to know** is the principle of allowing a subject to access information only when that access is necessary to perform a valid, authorized task. The central question is: **“For which specific task does this subject need to know this information?”**

The term originates with strict usage in formal information management and classified information. The NIST Glossary describes determining the need for access to specific information to perform authorized tasks; the definition must be read in the exact context of the source document. This lesson applies that principle to enterprise application IAM design rather than treating every commercial system as a classified-information system. Reference [NIST Glossary — need-to-know](https://csrc.nist.gov/glossary/term/need_to_know).

In an identity and access management platform, need to know connects three parts often kept separate: who is accessing, what their current task is, and what data is truly needed for that task. Connecting them pushes permission decisions beyond checking “logged in” or “holds staff role.”

After this lesson, learners can:

- Express information needs by subject, task, resource, operation, and duration.
- Distinguish need to know from least privilege, identity assurance level, and organizational title.
- Translate a business requirement into object-level and field-level authorization conditions.
- Spot secondary access paths via lists, exports, search, workloads, and caches.
- Design granting, auditing, and revocation so access ends per requirements once the need ends.

## 2. Information need must tie to an authorized task

### 2.1. Useful is not synonymous with necessary

A manager may find company-wide salary data “useful for reference,” yet usefulness does not create view rights. A developer may want to download production data to reproduce a bug, yet debugging needs do not automatically justify full customer PII.

When evaluating, ask whether the task can be completed with less data: aggregates, masked fields, synthetic datasets, or only the record of the exact transaction under review. If yes, the granted scope must reflect that appropriate option.

Need to know does not mean hiding everything until someone grants manual approval every time. Stable, recurring needs can be expressed via existing policies and assignments. For example, an instructor assigned to a class can view that class's submissions during grading; the system checks the assignment relationship automatically without requiring per-submission approval.

### 2.2. Requester claims are not proof

A field `reason="support"` in a request is merely caller-supplied data. If the server treats that field as sufficient grounds to grant access, anyone can self-declare a valid reason.

Grounds must be verified from workflows and trusted sources: the ticket exists, matches the tenant, is still open, is assigned to the caller, and the ticket's request type actually requires that kind of data. Approvers must also hold authority for the granted scope. A fake ticket or an unauthorized approver does not make an access need valid.

### 2.3. Needs have start and end times

Access needs can change when a ticket closes, a learner switches classes, an employee transfers departments, or a workload finishes its job. A once-valid assignment is not a permanent permission.

Duration can be defined by timestamps, business state, or both. For instance, permission to view support transcripts is valid during the work shift and only while the ticket remains open. Once either condition ends, subsequent requests must be denied per system policy.

## 3. Distinguishing from nearby concepts

| Concept | Core question | Example in learning platform |
| --- | --- | --- |
| Authentication | Which subject is using this identity? | Verifying staff account via SSO and MFA |
| Authorization | May the subject perform this operation on this resource? | Allow or deny opening a specific ticket |
| Need to know | Which authorized task demands this information? | Agent currently handling that exact learner's login ticket |
| Least privilege | What minimal permission set suffices to complete the task? | Read only required diagnostics; do not edit account or export entire profile |
| Separation of duties | Which responsibilities must stay separated? | Requester asking to view special data cannot self-approve their request |
| Data minimization | Does collected, processed, or provided data exceed purpose? | Return transaction status instead of full payment details |

Need to know and least privilege reinforce each other, yet are not completely separate boxes. Least privilege also considers resource scope and duration, not just verbs like `read`, `write`, `delete`. Need to know emphasizes the business justification for accessing information; from that justification, part of the minimal permission scope can be derived.

A read-only account can still violate need to know if it reads every profile across every tenant. Conversely, needing to view a profile does not create edit, delete, or re-grant rights over that profile.

MFA increases confidence in authentication per the deployed mechanism. It does not prove the newly authenticated person needs to know another project's data. Similarly, SSO enables using an identity across systems, while the target application must still determine that identity's needs and rights in its own data domain.

## 4. A model for expressing access needs

Instead of describing “support department may read user data,” a specific need can be described by the following set of details:

```text
Subject:     active support agent
Task:        handle ticket T-842 assigned to that exact agent
Resource:    diagnostic summary linked to ticket T-842
Operation:   read
Scope:       same tenant, exact learner of the ticket
Conditions:  ticket open, grant active
Duration:    from grant issuance until expiration or ticket closure
Grant src:   valid assignment and approval workflow
Data level:  fields needed for diagnostics; excludes secrets
```

This is an example design model, not a token standard or mandatory IAM schema. Depending on business logic, some conditions may be derived from assignment data rather than stored as a separate grant.

An illustrative decision can be expressed as:

```text
ALLOW when simultaneously:
    identity and account are valid
    AND subject belongs to the exact target tenant
    AND holds appropriate business capability
    AND valid task is currently assigned to the subject
    AND resource belongs to that exact task
    AND operation and data level lie within permitted scope
    AND grant, validity window, and current state all satisfy policy
```

Do not turn this model into a rigid formula applied to every system. For example, accessing public content does not require a ticket. The goal is identifying the grounds needing verification for the exact access type, rather than adding mechanical conditions or skipping business rationale.

## 5. Titles, roles, and classification levels are not enough

### 5.1. Same role still has different scopes

Lan and Minh both hold the `SUPPORT_AGENT` role. Lan is handling ticket T-842 in tenant A; Minh is handling ticket T-901 in the same tenant. If the API checks only the support role, Minh can read ticket T-842's transcript despite not being assigned.

Checking appropriate roles tells which functional group the subject belongs to. Checking assignments tells which specific objects the subject has a task for. The system may need both, alongside other limits.

A manager title also does not automatically create rights to read everything subordinates can see. A manager may only need an aggregate report. If the product requires detailed profile supervision rights, that permission must be defined separately, tied to the supervision task and matching scope.

### 5.2. Clearances and compartments in classified models

In an illustrative system using information classification, policy may require the recipient to hold corresponding clearance, belong to the right information compartment, and have a task requiring the document. Meeting a classification threshold does not automatically satisfy project or task relationships.

For instance, someone cleared for sensitivity level X may still be barred from reading project Y documents without an assignment and compartment conditions for Y. Exact labels and condition combining depend on each organization's policy; never infer a universal rule from this example.

Do not treat labeling “confidential” as a standalone solution. Labels state how resources should be protected; systems still need trustworthy sources to establish who has a task on the resource and where those conditions are enforced.

## 6. Expressing need to know with authorization models

### 6.1. RBAC for functional groups

RBAC uses roles to group permissions. It fits relatively stable needs like instructors, learners, or support agents. However, a broad role rarely captures individual classes, projects, tenants, and assignment durations.

One combination lets the role grant participation in grading features, while the instructor–class relationship and grading-period state determine which submissions open. There is no need to create a new role per learner if data relationships already express that scope.

### 6.2. ABAC for attributes and conditions

ABAC evaluates attributes of subjects, objects, operations, and potentially environment against policy. This is one way to express conditions like data type, unit, active task, and access time. This foundational approach is presented in [NIST SP 800-162 — Guide to Attribute Based Access Control](https://csrc.nist.gov/pubs/sp/800/162/upd2/final).

In an illustrative design, policy can use `actor.active`, `ticket.assigneeId`, `ticket.tenantId`, `resource.ticketId`, and server timestamp. What matters is attribute source and lifecycle: `actor.department` managed by HR differs from a same-named field sent in a browser body.

A signed attribute is not implicitly suitable for every application. Trust the issuer for the exact attribute, audience, and intended usage. A role assigned by a partner organization may need mapping before use in a local tenant.

### 6.3. Relationships and ACLs for specific objects

Relationships like “assigned to ticket,” “instructor of class,” or “project member” often express needs more clearly than generic job titles. ACLs can list subjects allowed to read a document; relationship-based systems can derive rights from managed relationships.

Model names do not replace data accuracy. If anyone can add themselves to a project group, checking project membership ceases to be strong proof. Protect creation, editing, and revocation of relationships used as policy inputs.

## 7. Flow for granting and using permissions by need

A flow for permission to view sensitive support transcripts might include:

1. Staff member is authenticated and receives a ticket assignment through a valid workflow.
2. System determines what data type is needed to resolve it; if a summary suffices, do not grant full transcripts.
3. If expansion is needed, a request goes to an authority with clear reason, scope, and expiration.
4. Approval creates a grant bound to subject, ticket, data type, and permitted actions.
5. Each access is checked against the grant and current business state; results are logged for audit appropriately.
6. Ticket closure, grant expiration, reassignment, or grant revocation removes the allow condition.

```mermaid
flowchart TD
    A[Valid task] --> B[Determine required information]
    B --> C[Assignment or authoritative approval]
    C --> D[Scoped and time-bounded grant]
    D --> E[Request to read resource]
    E --> F[Check identity, task, resource, and grant]
    F --> G{Conditions met?}
    G -- Yes --> H[Return only permitted data]
    G -- No --> I[Deny access]
    H --> J[Record appropriate audit]
    I --> J
    K[Close task or revoke] --> L[Update state and enforcement points]
    L --> F
```

Not every permission needs a two-step approval workflow. The flow above fits illustrating a sensitive case; routine permissions may be granted automatically from controlled assignments. Whether automatic or manual, it must be explainable why a right exists and what terminates it.

## 8. Java example: reading data of the exact assigned ticket

The example below uses Java 17+ `record` syntax and illustrates only the decision portion. The application has authenticated the caller; the service loads actor, ticket, and grant from trusted server sources. The client may pass the ID to access, but must never supply an `Actor` or `Grant` as allow proof.

Policy assumes reading summary and reading transcript are two separate actions. A summary grant does not imply a transcript grant.

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;
import java.util.Set;

public final class SupportAccessPolicy {
    public enum Action {
        READ_SUMMARY,
        READ_TRANSCRIPT
    }

    public record Actor(
            String id,
            String tenantId,
            boolean active,
            boolean supportAgent) {}

    public record Ticket(
            String id,
            String tenantId,
            String assigneeId,
            boolean open) {}

    public record Grant(
            String actorId,
            String tenantId,
            String ticketId,
            Set<Action> actions,
            Instant validFrom,
            Instant validUntil,
            boolean active) {
        public Grant {
            actions = Set.copyOf(actions);
            Objects.requireNonNull(validFrom);
            Objects.requireNonNull(validUntil);
            if (!validFrom.isBefore(validUntil)) {
                throw new IllegalArgumentException("Invalid validity range");
            }
        }
    }

    public record Decision(boolean allowed, String reasonCode) {}

    private final Clock clock;

    public SupportAccessPolicy(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    public Decision decide(
            Actor actor, Ticket ticket, Action action, Grant grant) {
        if (actor == null || ticket == null || action == null || grant == null) {
            return deny("MISSING_CONTEXT");
        }
        if (!actor.active() || !actor.supportAgent()) {
            return deny("INELIGIBLE_ACTOR");
        }
        if (actor.id() == null || actor.tenantId() == null
                || ticket.id() == null || ticket.tenantId() == null) {
            return deny("INVALID_CONTEXT");
        }
        if (!actor.tenantId().equals(ticket.tenantId())
                || !actor.tenantId().equals(grant.tenantId())) {
            return deny("TENANT_MISMATCH");
        }
        if (!ticket.open() || !actor.id().equals(ticket.assigneeId())) {
            return deny("NO_ACTIVE_ASSIGNMENT");
        }
        if (!grant.active()
                || !actor.id().equals(grant.actorId())
                || !ticket.id().equals(grant.ticketId())
                || !grant.actions().contains(action)) {
            return deny("GRANT_SCOPE_MISMATCH");
        }

        Instant now = clock.instant();
        if (now.isBefore(grant.validFrom())
                || !now.isBefore(grant.validUntil())) {
            return deny("GRANT_NOT_CURRENT");
        }
        return new Decision(true, "ACTIVE_TASK_AND_GRANT");
    }

    private static Decision deny(String reason) {
        return new Decision(false, reason);
    }
}
```

The validity range in the example is `[validFrom, validUntil)`: start is inclusive, end is exclusive. A server-managed `Clock` avoids relying on caller-declared timestamps and enables deterministic timestamp testing when the application runs tests.

The `actions` set is copied upon grant construction to prevent accidental mutation of the source collection from altering rights of an active object. Grants with invalid time ranges are rejected immediately upon construction. In a real application, data loading must also validate schemas, identifiers, and data sources; policy-loading errors must never turn into allow.

Checking `ticket.assigneeId` expresses task justification. Checking `grant.ticketId` binds the grant to the specific object. Checking `actions` bounds the kind of information exposed. These three checks address different problems; none may be dropped simply because the other two passed.

This is not the entire protection path yet. The service calling policy must:

- Stop reading and returning data if `allowed` is `false`; an ignored decision protects nothing.
- Verify the transcript or summary resource actually belongs to the checked ticket, not checking ticket A and returning ticket B's file.
- Use dedicated DTOs returning only allowed fields; never return the full entity and rely on the browser to hide fields.
- Protect every equivalent entry point such as download endpoints, exports, and background tasks.
- Handle assignment, grant, or resource changes occurring between evaluation and execution per required consistency levels.

If resources sit in object storage, deciding allow before generating a download link must still bind to the exact object. A pre-signed URL often carries its own permission and expiration traits; revoking a grant in the application does not automatically invalidate every issued URL. Design must account for lifetime limits and revocation capabilities of the chosen storage mechanism.

## 9. Checking at record and field levels

### 9.1. Opening a ticket does not mean opening the entire profile

A ticket may reference a learner, orders, and courses. Never infer permission to read all three objects solely because the caller may open the ticket.

Determine the data needed for each function. For login issues, the summary might hold only internal learner ID, last login time, and sanitized error code. There is no need to return password hashes, MFA seeds, recovery codes, session cookies, or access tokens. Those authentication secrets should never appear in routine diagnostic views.

Two DTOs can express two data levels:

```text
SupportSummary:
    ticketId, learnerReference, lastLoginStatus, diagnosticCode

SupportTranscript:
    ticketId, messagesAllowedForSupport, redactedAttachments
```

Field names are illustrative. `redactedAttachments` is not a guarantee that naming it so performed redaction; the system needs corresponding logic and verification. When retrieving a reduced view, still verify the caller is permitted to read that exact view of that exact object.

### 9.2. Lists, searches, and statistics

An API might protect `GET /tickets/{id}` well yet let `GET /tickets` return every ticket. Callers still learn learner names, request titles, and timestamps outside their tasks.

Scope must apply to both data and result metadata: record counts, pagination, search suggestions, attachment names, or summary dashboards. If an actor may view only assigned tickets, list queries must reflect that scope per the corresponding policy.

Do not load all data to the frontend and hide unauthorized rows. Once data reaches the client, display conditions are no longer a security boundary.

OWASP recommends deny by default and checking permissions on every request; check points must be consistently enforced across the application. These implementation principles help turn a business need into real access decisions. See [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

## 10. Workloads, integrations, and asynchronous processing

### 10.1. Workload identities also need task scope

Need to know does not apply only to interactive UI users. A workload counting learners per class may not need emails or submission content. A notification service may need only recipient addresses and selected message templates rather than read access to entire profiles.

Workload identity identifies which process is calling, yet still requires specifying that process's data and operations. Sharing one broad-privilege service account across all tasks undermines bounding and explaining each task's needs.

### 10.2. Service permissions are not every caller's permissions

A service with database connectivity broad enough to operate must not use that privilege to serve arbitrary client requests. For instance, a report export feature must verify which classes or tenants the requester may export before the service reads data.

`requestedBy`, `tenantId`, or `purpose` fields inside a message do not by themselves prove delegation. Verify message origin, represented identity, assigned scope, and relationships among them. If tokens or capabilities are used for tasks, constrain audience, resource, action, and lifetime appropriately.

### 10.3. Needs can end before a job runs

Suppose an agent requests a transcript export at 09:00, yet the job starts at 09:10 after the ticket was reassigned. The system must specify clearly whether to use permissions at intake time or re-check at execution time.

For policies requiring active assignment at access time, the job must re-check. If business rules allow an approved request to proceed, an explicit delegation for the job itself with clear scope and lifecycle is needed. Never let queue implementation details accidentally dictate permission semantics instead of policy.

## 11. Permission lifecycle and revocation latency

### 11.1. Task changes must reach enforcement points

Marking a ticket “closed” in one database is not enough if the transcript-reading service uses a stale assignment cache. Similarly, removing a role in an admin system does not strip claims from an unexpired token.

Identify everywhere permission data is used: application servers, policy engines, caches, API gateways, background workers, or storage systems. Then pick suitable mechanisms such as reading current state, cache invalidation, session management, or short-lived credentials. Each mechanism has limits; short token lifetimes bound some delays yet do not replace all immediate revocation requirements.

### 11.2. Decision caches need sufficient context

Caching solely by `actorId` can reuse ticket A's decision for ticket B. Caching solely by role can confuse decisions across members of the same department.

A decision cache design must consider facts actually affecting policy: subject, tenant, action, resource, policy version, and relevant attribute versions or states. TTLs must respect grant expiration times; early revocation and assignment changes still need explicit handling.

### 11.3. Check close to time of use

If allow is checked and a sensitive read occurs much later, the need may have changed. Transactions, resource versions, re-checks, or other consistency mechanisms may be needed depending on the system.

One database's transaction does not automatically guarantee consistency with a remote grant store. State guaranteed bounds and acceptable lag explicitly rather than promising every component sees changes instantaneously.

## 12. Auditing and ability to explain needs

An audit record should help answer: who accessed, under which task, which data, which operation, based on which grant or policy, and with what outcome. Logging only “user opened page successfully” is rarely enough to explain why they were allowed to view information.

Illustrative internal event:

```text
event_type=SUPPORT_DATA_ACCESS
actor_id=agent-17
tenant_id=tenant-A
task_id=T-842
resource_kind=SUPPORT_TRANSCRIPT
action=READ_TRANSCRIPT
grant_id=grant-524
decision=DENY
reason_code=NO_ACTIVE_ASSIGNMENT
policy_version=support-access-v3
request_id=req-764
```

IDs and reason codes are illustrative application data. External responses should not necessarily return full internal reasons, as they can disclose resource existence or authorization structure. Pick messages per the API contract and recipient rights.

Do not log transcript contents, credentials, or secrets just to prove access occurred. Audits are also sensitive information requiring protection and proper retention. Ticket handlers must not implicitly be allowed to read or delete the entire organization's audit logs.

Reviews can hunt for grants with no active task, accounts that switched departments yet kept rights, workloads reading more data than needed, and temporary grants that failed to expire properly. Low usage is a signal to investigate, not by itself enough to conclude every standby privilege is unnecessary.

## 13. Common mistakes

| Practice | Why it fails need to know | Remediation |
| --- | --- | --- |
| Every support agent reads every ticket | Functional role does not express per-ticket tasks | Check assignment, tenant, and data scope |
| MFA allows opening sensitive profiles | Auth level does not create business rationale | Check task need and grant separately |
| Caller sending `purpose=support` suffices | Self-declared purpose can be spoofed | Bind to verified server tasks and workflows |
| Read permission allows dumping entire DB | Read-only mode can still leak massive data | Bound record sets, fields, export paths, and time |
| Close ticket yet keep unbounded grant | Need ended while access remains | Tie task state to expiration and revocation |
| Protect only detail pages | Lists, search, files, and exports still leak data | Cover every read path touching the same data |
| Infra admins always see all content | Operational rights do not prove business need to read content | Separate operational rights from business read rights |
| Encrypting data is enough | Those able to decrypt can still receive excess scope | Control decryption conditions and output access |

The principle also cannot strictly prevent someone who legitimately read data from remembering, photographing, or copying it. Once information is disclosed, revoking permissions does not make the recipient forget the content. Thus, choosing initial data levels, download limits, device protections, and information-handling processes must support one another per context.

## 14. Emergency access and controlled exceptions

An incident may require an on-call responder to access data outside normal assignments. Proper handling defines a valid emergency task and corresponding grant flow, rather than treating a caller-entered word “emergency” as a condition bypassing all checks.

For instance, a designated responder may request short-term access to a set of profiles to investigate a widespread outage. Access may require step-up authentication, incident reference, data scope, notifications to owners, and post-incident review per policy. Authority to activate exceptions must also be protected.

Never use shared indefinite accounts as a default exception. Preserve accountability to specific identities, end access after the incident, and inspect generated artifacts such as export files or investigation credentials.

Some incident-response roles may require pre-established broad scope to ensure operability. That scope still needs a defined task, accountable subject, and appropriate usage controls. Need to know does not mean intentionally slowing down essential operations; it demands clear grounds for access.

## 15. Applied scenario

Suppose platform policy requires: active support agent, same tenant, currently assigned to an open ticket, and unexpired grant for each data type. Consider these requests:

| Scenario | Decision under illustrative policy | Rationale |
| --- | --- | --- |
| Lan assigned T-842, valid summary grant, reads T-842 summary | Allow if remaining conditions hold | Matching task, data, and action |
| Lan holds summary grant only, requests T-842 transcript | Deny | Lacks scope for that data type |
| Minh holds same role as Lan but not assigned T-842 | Deny | Missing active assignment |
| Lan assigned T-842, request returns file of T-901 | Deny | Resource does not belong to checked task |
| Lan holds unexpired grant but ticket is closed | Deny | Task condition no longer holds |
| Manager completes MFA and opens all transcripts for reference | Deny without matching supervision authority | Title and MFA do not create read need |
| Analytics workload needs counts only but requests all submission texts | Do not grant that scope without another valid need | Requested data exceeds described task |

Design policy for three tasks: an instructor grading an assigned class, an accountant reconciling a transaction, and a workload sending schedule-change notifications. For each task, identify:

1. Which source confirms the subject and assignment are valid?
2. Which records and fields are truly necessary?
3. Which actions are permitted, and which actions require a different grant?
4. Which event terminates the need, and how soon do enforcement points see that event?
5. Do lists, exports, attachments, and background tasks share the same limits?
6. What audit trail explains decisions without over-logging sensitive data?

A design applying need to know must explain the link between subject, task, and disclosed information. When that link changes, access decisions must change according to defined policy.
