# Threat Actor

## 1. What Is a Threat Actor?

A **threat actor** is an individual, group, or organization capable of initiating or executing behavior that threatens a system's assets and security objectives. In threat modeling, what matters is not merely the actor's name, but **what they want to achieve, what capabilities they have, what privileges they already hold, and where they can reach the system**.

For example, someone holding a legitimate account in tenant A might want to read tenant B's records. They do not need to break login if the record-reading path lacks object-level authorization checks. Asset, objective, and initial privilege help the team pinpoint authorization requirements that a vague goal like "stop hackers" misses.

Another actor may lack an account yet have resources to automate many requests. For them, signup, account recovery, or public features become entry points. Controls chosen here differ from those stopping a background service with stolen credentials from accessing out-of-scope data.

In this lesson, actors are modeled by system-relevant behavior and capabilities. User mistakes, operator errors, and dependency faults also require analysis as harmful event sources, without automatically attributing malicious intent to every mistake.

The ultimate goal is translating actor understanding into concrete requirements for authentication, authorization, data protection, logging, response, and recovery, alongside verifiable evidence across the development lifecycle.

## 2. Distinguishing Actors from Related Concepts

| Concept | Meaning | Example |
|---|---|---|
| Threat actor | Party initiating or executing behavior contrary to security objectives | User abusing a valid account to read unauthorized records |
| Business role | Expected set of responsibilities or permissions in the system | Maintenance requester, technician, tenant admin |
| Technical identity | Principal authenticated and authorized by the system | User account, service identity, or partner account |
| Execution means | Component used to send requests or run behaviors | Browser, automation script, process, or compromised workload |
| Actor goal | Outcome the actor seeks to achieve | Read data, alter history, escalate privileges, or disrupt service |
| Technique or behavior | How an actor pursues the goal in a scenario | Swapping record references, replaying requests, abusing export rights |
| Threat | Scenario capable of harming assets | User A uses B's reference to download B's record |
| Weakness | Condition enabling the scenario | API checks login only, not tenant relationship |
| Risk | Likelihood and consequences of the scenario against objectives | Cross-customer data exposure and loss of confidence in isolation |

### 2.1. One Identity Does Not Equal One Real Person

If a technician's account is compromised, the system observes requests bearing the technician's technical identity while the actual actor is someone else. Actor profiles must distinguish **the assigned account holder** from **whoever currently controls the credentials or session**.

Likewise, a log entry showing identity `export-worker` does not prove a legitimate process behaved as intended. Credentials may be stolen, the process controlled, or input data crafted to make the service act improperly.

Automation scripts or bots may be an actor's execution means. Models can describe automated behavior before knowing who operates it, without inferring human intent or identity solely from an IP address or request pattern.

### 2.2. Valid Roles Can Still Participate in Threat Scenarios

A tenant admin authorized to grant roles in A is not automatically allowed to grant roles in B. A partner allowed to read assigned tickets is not allowed to read full customer history. A user allowed to export data can still abuse export volume or purpose.

Thus, an actor being signed in or holding the right role name does not conclude analysis. Document actions, resources, scope, state, and privilege-usage conditions.

## 3. Identifying Actor Groups by System Relationship

The groups below are starting points, not an exhaustive list for every project.

| Scenario Group | Initial Privileges or Reachability | Factors to Examine |
|---|---|---|
| Unauthenticated outsider | Public features, login flows, or exposed interfaces | Enumeration, spoofing, resource abuse, info from errors and public outputs |
| Valid user abusing privileges | Regular account within one domain or tenant | Cross-object access, scope bypass, self-elevation, business-flow abuse |
| Account-takeover actor | Stolen user session or credentials | Permitted actions under compromised identity, bulk exports, persistence |
| Operational insider | Support tools, hosts, data stores, or role-based config privileges | Broad rights, direct access, tampering with evidence, bypassing app flows |
| Scoped privileged user | Admin rights within one tenant or function | Cross-scope grants, delegation abuse, recovery routes |
| Workload or service-identity controller | Service credentials or ability to run inside a process | Readable/writable resource scope, internal call paths, lateral privilege spread |
| Third party or compromised third party | Integrations, partner accounts, support agents, or supply chain | Delegation scope, lifetime, indirect access, termination workflows |

Do not assume outsiders are low-skilled or insiders are high-skilled. Two actors sharing a goal can differ dramatically in knowledge, privileges, and operational scale.

Insiders also do not necessarily hold malicious intent. Models must separate deliberate abuse, compromised accounts, and accidental mistakes. Scenarios may share controls while differing in assumptions and assessment methods.

## 4. Building Actor Profiles Sufficient for Decisions

### 4.1. Attributes to Record

| Attribute | Question to Answer | Value for Requirements |
|---|---|---|
| Goal | What does the actor want to read, alter, destroy, or control? | Identifies assets and consequences to prevent |
| Initial privileges | Unauthenticated, regular user, local admin, or service privilege? | Selects negative tests matching exact privilege level |
| Reachability | Calls APIs, uses support tools, reads stores, or executes in workloads? | Identifies surfaces and boundaries needing enforcement |
| Knowledge | How much API structure, resource IDs, configs, or internal processes do they know? | Avoids relying on hiding observable information |
| Capability and resources | Can they automate, persist access, control multiple accounts, or collude? | Sets scale limits and examines combined paths |
| Input control | Which parameters, files, messages, sessions, configs, or data can they alter? | Pinpoints untrusted inputs and verification methods |
| Constraints | What lies outside capabilities in this scenario? | Keeps models concrete and highlights unexamined scope |
| Signals and evidence | What is known, what is assumed, and what is merely a signal? | Prevents mistaking hypotheses for confirmed capabilities |

True motives may remain unknown. To write authorization requirements, modeling an actor with clear assumed capabilities and goals—such as "regular user trying to read out-of-scope records"—usually suffices without identifying real individuals.

### 4.2. Separate Capabilities Instead of Using Broad Labels

Two commonly conflated situations require separation:

- **Service credential exposure:** the actor can invoke interfaces accepting those credentials, within actual network and privilege bounds.
- **Controlling the service process:** the actor can influence execution, read in-memory data, or wield privileges held by that process under the concrete model.

The second opens paths unavailable in the first. Simply writing "service compromised" leaves unclear whether to check API call privileges, host privileges, or both.

Similarly, sending high request rates does not grant database-write access. Model each privilege separately, then examine combined scenarios when justified.

### 4.3. Record Assumptions and Changeable Bounds

A profile may assume the actor knows API formats and holds one valid account, yet cannot edit server policies. That bound scopes one path; it does not exclude policy compromise from the broader model.

Decision-critical assumptions need evidence or must be marked pending verification. Never use "actor does not know object IDs" to skip authorization checks if IDs can be shared, logged, or inferred in normal operations.

## 5. Illustrative Profile for a Regular Account

Consider a multi-tenant maintenance management system. Users create tickets, technicians view assigned tickets, partners assist within delegated scope, admins manage roles, and workers export history.

The profile below is an analytical template, not describing a real person or confirmed finding:

```yaml
actor_profile_id: ACT-01
description: authenticated_user_attempting_cross_tenant_access
initial_access:
  account_role: ordinary_user
  tenant_scope: tenant_A
objectives:
  - read_maintenance_records_outside_authorized_scope
  - obtain_exported_attachments_from_another_tenant
capabilities_assumed:
  - call_documented_and_observable_application_apis
  - modify_client_controlled_parameters
  - replay_requests_within_available_access
  - automate_requests_within_accessible_interfaces
knowledge_assumed:
  - API_formats_can_be_known
  - some_resource_references_may_be_observed
not_assumed_in_this_scenario:
  - database_administrative_access
  - ability_to_modify_server_authorization_policy
  - control_of_the_identity_provider
questions_to_validate:
  - whether_direct_file_download_bypasses_application_checks
  - whether_background_exports_preserve_tenant_scope
```

This profile guides designing tests with an actually signed-in account, rather than testing only unauthenticated rejection. It also ensures examining APIs, files, and background jobs.

If a regular account turns out to also reach support tools or an integration key, update capabilities and reachability. Never freeze a profile merely to keep old conclusions valid.

## 6. Placing Actors onto the System Model

### 6.1. Separating Actor, Identity, and Execution Path

```mermaid
flowchart LR
    U[User or account controller] -->|User session| A[Maintenance API]
    P[Partner or partner account controller] -->|Scoped and time-bound delegation| A
    M[Tenant admin] -->|Admin actions| A
    A -->|Tenant-scoped permissions and records| D[(Business store)]
    A -->|Delegated job| Q[(Queue)]
    Q --> W[History export worker]
    W -->|Limited service privileges| D
    W --> O[(Result store)]
    A -->|Check result download| O
    A --> L[(Audit store)]
    W --> L
```

The diagram depicts paths to analyze, not proof that permissions and checks exist. Someone holding stolen worker credentials enters the service path; actual privileges and network reachability dictate what they can do.

Boundaries to examine include account–resource, tenant–tenant, partner–assigned ticket, requester–approver, and API–worker. Every boundary needs explicit permission grounds, not just placement on a network map.

### 6.2. Comparing Intended Privileges Against Actual Capabilities

| Designed Principal | Intended Privileges | Behavior Contrary to Objective to Model |
|---|---|---|
| Regular user | Read, create, or update records in granted scope | Swap references, self-change roles, access out-of-scope files or results |
| Technician | Work on assigned tickets per workflow | Read unassigned tickets, alter results past permitted timing |
| Partner | Access exact tenant, tasks, and delegated window | Retain access post-termination, broaden scope, export unrelated history |
| Tenant admin | Grant roles within permitted scope | Grant roles in other tenants, exceed delegable role set, or self-approve when barred |
| History export worker | Read data and write results for assigned jobs | Read all tenants, alter roles, write wrong result owner, or act on forged inputs |

Intended privileges must be compared against real configs and call paths. A worker described as "read-only" whose credentials actually permit editing roles still creates a larger blast radius than assumed.

### 6.3. Preventing Services from Acting Out of Scope on Callers' Behalf

A low-privilege actor unable to read a store directly can still make a high-privilege service act on their behalf. For example, the API derives tenant from verified context, yet the worker reads tenant from a self-asserted field inside the job payload. The worker's broad privileges then bridge across data boundaries.

Requirements must govern service identity, job origin, delegated scope, and initiator permissions per policy simultaneously. Authenticating the worker alone does not fix bad job contents; checking the user only at creation time does not guarantee later steps stay within scope.

## 7. From Actor Goals to Scenarios and Risks

### 7.1. Writing Scenarios with Initial Conditions

A useful structure:

> An actor with privileges and capabilities X, via reachability path Y, can perform behavior Z due to weak condition W, impacting asset A and causing consequence B.

Example:

> Someone controlling a partner account allowed to view assigned tickets can use the export feature to retrieve full customer history if the export job checks only the partner role without binding ticket sets and delegation expiration.

This scenario includes goal, initial privileges, path, and weak condition. It drives requirements checking scope and lifecycle permissions rather than simply adding another login layer.

### 7.2. Scenarios to Examine in the Example

| ID | Actor and Initial Privileges | Goal or Behavior | Consequence and Related Requirements |
|---|---|---|---|
| TAC-01 | Valid user in tenant A | Read B's records or files by swapping references | Cross-tenant disclosure; TA-02, TA-03 |
| TAC-02 | Controller of a user account | Invoke privileged actions or export out of scope | Privilege escalation and expanded impact; TA-01, TA-02, TA-05, TA-07 |
| TAC-03 | Partner with bounded delegation | Read outside assigned tickets or continue post-expiry | Cross-organization privilege abuse; TA-04, TA-10 |
| TAC-04 | Holder of worker credentials | Use service privileges for broad reads, role changes, or tampering results | Impact propagation from service identity; TA-06, TA-08, TA-10 |
| TAC-05 | Admin scoped to tenant A | Grant roles in B or alter content post-approval | Crossing privilege domains; TA-03, TA-05 |
| TAC-06 | Party able to automate requests within reachability | Spawn excessive jobs or expensive queries | Disruption and impact on other parties; TA-07 |
| TAC-07 | Former controller of a revoked account | Use stale state post-recovery to regain entry | Unintended access restoration; TA-10, TA-11 |

Scenarios do not prove weaknesses exist. Document existing controls and evidence to distinguish hypotheses needing prevention from confirmed findings.

### 7.3. Motive Does Not Replace Capability Evidence

Motives may include financial gain, data theft, altering results, disruption, hiding tracks, or misusing authority. Motives help explain objectives and consequences, yet do not prove an actor can execute an attack path.

Someone with strong motive but no reachability differs sharply from someone already holding active credentials. Evaluate concrete conditions rather than assigning risk purely from labels like "insider," "partner," or "sophisticated actor."

Do not substitute demographic traits or guesses about real identity for privileges, capabilities, and behaviors. For specifying requirements, capability descriptions are clearer and more verifiable.

## 8. Translating Actor Profiles into Security Requirements

### 8.1. Translation Principles

For each assumed capability, ask which invariants the system must maintain even when the actor exercises that capability. For example:

- If the actor modifies any browser field, permissions must come from verified context and be enforced against resources.
- If the actor knows another resource's reference, knowing an ID must not suffice to read or edit.
- If the actor holds a compromised valid session, high-impact actions may need extra verification and scope bounds.
- If the actor holds service credentials, service privileges must limit impact and remain revocable.
- If the actor automates requests, control resource budgets rather than relying on manual UI pacing.

Each requirement should state principal, action, resource, scope, failure behavior, and acceptance evidence. Avoid vague statements like "block external actors" or "trust insiders."

### 8.2. Illustrative Requirement Set

Durations and limits below belong to **a hypothetical project** to illustrate measurability. Real projects must select values based on impact, operational capacity, and applicable policy.

| ID | Requirement | Acceptance Criteria |
|---|---|---|
| TA-01 | Every business path requiring identification must verify identity against approved issuer, lifetime, and usage context; caller-sent account or service names do not count as proof. | Test missing proof, expired proof, wrong context, wrong issuer, and spoofed service name; no privileges granted outside conditions. |
| TA-02 | Every read, edit, and download must enforce permissions by action, object, tenant, and relevant relationships; applies across APIs, background jobs, and file paths. | Use signed-in accounts to swap resources, tenants, actions, and access paths; no unauthorized reads or changes. |
| TA-03 | Role, owner, and tenant fields must not change via standard profile/record updates; altering these requires separately authorized actions and rules. | Inject protected fields into update payloads, alter references, and call APIs directly; relationships and privileges remain unchanged outside workflow. |
| TA-04 | Partner privileges must bind to tenant, task set, actions, and end timestamp; past expiration, access under that delegation ceases. | Test valid role on wrong tenant, wrong task, or past expiry; inspect APIs, downloads, and queued jobs per policy. |
| TA-05 | Granting broad admin rights must require approved step-up verification fresh within 5 minutes and independent approval per policy; approval binds to recipient, privileges, and scope. | Test under-verified sessions, expired auth, barred self-approval, post-approval edits, and replayed approvals; no out-of-policy grants. |
| TA-06 | Worker identities may read and write only resources needed for delegated jobs; no role-admin or backup-deletion rights. Job references must validate against trusted scope. | Use service credentials in test environments to invoke out-of-purpose actions and tampered jobs; operations fail with no out-of-scope data exposed. |
| TA-07 | The illustrative export flow caps active jobs at 2 per tenant and 20 system-wide, with max 60 seconds per execution; admission and queuing policies must be predefined. | Test boundary counts, expensive queries, and job floods; limits enforced without dropping authorization or causing side effects outside service targets. |
| TA-08 | Admin, delegation, export, and revocation events must log verified technical identity, scope, action, outcome, timestamp, and correlation ID; distinguish initiator from executing service. | Reconcile test operations across stages; never treat self-asserted identity as verified or lose needed correlation. |
| TA-09 | Logs, traces, error responses, and support tools must not hold credentials, keys, or plaintext records beyond approved purposes; retained references have separate read permissions and retention. | Run canary data across success, denial, and error paths; inspect field sets, permissions, and retention of secondary stores. |
| TA-10 | After revoking a session, permission, or credential per incident procedures, designated dependent paths must stop accepting it within 60 seconds, including caches and related jobs. | Replay old credentials across APIs, downloads, and workers post-revocation; verify live enforcement across enforcement points, not just UI state. |
| TA-11 | Recovery must re-apply revocations and delegation terminations effective after the backup before serving affected resources; never auto-reactivate removed credentials. | Restore backup when identities were active, then apply decision history; revoked identities and relationships do not return to service unlawfully. |

TA-05 holds only against scenarios where extra conditions truly constrain actor capabilities. If one party controls both requester and approver accounts, independence may fail. Models must record collusion or multi-account takeover risks where relevant.

TA-06 must be backed by actual privileges and resource-binding enforcement. If worker data rights remain broad, code-level checks alone may not withstand full process compromise. Narrow rights at suitable boundaries or record and manage residual risk.

TA-10 does not assume revoking one credential type revokes all others. User sessions, integration tokens, service keys, and issued files may follow distinct mechanisms. Enumerate scope and enforcement points for verification.

## 9. Prioritizing by Actor Without Over-Speculation

Prioritize by reachability, initial privileges, assets, scale, and consequences. An actor with a regular account can cause major impact if tenant isolation fails; never rate risk low merely because they lack admin rights.

Conversely, avoid assuming every actor simultaneously controls identity systems, databases, logs, and backups. Overbroad assumptions obscure which controls work and what is actually protected.

Start with justified profiles detailing exact privileges and capabilities, then analyze combined scenarios when warranted. If obtaining one privilege opens a path to another, document that chain and where controls halt lateral movement.

When scoring likelihood and impact, state definitions and assessment timeframe. Actor labels or skill ratings are not probabilities. Having zero observed incidents also proves neither absence of interested actors nor control effectiveness.

Growing tenant counts, adding sensitive data, or expanding partner rights can change consequences for the same actor profile. Never carry old decisions blindly into new scope.

## 10. Testing Using Each Profile's Privileges and Capabilities

### 10.1. Selecting Test Principals Matching Scenarios

Testing only that unauthenticated requests fail misses many threats from valid account holders. Test plans need mock identities across varied scopes with matching synthetic data.

| Test Principal | Action and Condition | Expectation |
|---|---|---|
| Unauthenticated | Request business resources requiring identification | Receives no protected data or privileges |
| Authorized user A | Read records inside own A scope | Receives exact content, not blocked by overbroad rules |
| User A knowing record B's ID | Swap references via APIs, files, and exports | Cannot read or modify B's content; no out-of-scope side effects |
| Partner with active delegation | Act on tickets within exact scope | Completes granted actions without expanding scope |
| Same partner account | Access other tasks or reuse expired privileges | Denied per policy at relevant checkpoints |
| Tenant-A admin | Grant roles in B or alter content post-approval | Blocked from out-of-scope grants or post-approval tampering |
| Worker identity | Run scoped jobs, then attempt role administration | Valid jobs succeed; out-of-scope actions fail |
| Revoked credentials | Replay via APIs, workers, and downloads past cutoff | Disallowed from acting on stale credentials |

Inspect responses, returned payloads, and stored state. An error returned after changing owners or writing out-of-scope output still violates the objective.

When using valid identities to simulate stolen credentials, the system may rightly allow actions within that identity's privileges. Never require authentication mechanisms to magically recognize that a valid credential holder is an attacker. Reduce that risk via narrow scope, conditions on sensitive actions, scale limits, detection, and timely revocation.

### 10.2. Testing Relationships and Timing

Many defects emerge only when privileges, assignments, or owners change mid-flow. Examine at least these scenarios:

- User held access at job creation but lost it before execution or download.
- Partner contract ended or delegation expired while jobs sat queued.
- Grant details altered after approval.
- Two requests concurrently consuming a single-use entitlement.
- A session or cache has not yet received a permission update.
- Restored backup contains once-valid relationships now terminated.

Policy must specify when permissions are checked and how running jobs behave. Do not let each component invent its own interpretation.

### 10.3. Evidence Proportionate to Impact

High-impact scenarios may warrant boundary reviews, adversarial testing, real-privilege audits, and appropriately independent reviewers. Evidence must tie to tested versions, configs, and paths.

Testing an API does not verify file-store permissions; testing service permissions does not verify code preserves tenant scope; testing UI does not cover support tools. Derive evidence layers from capabilities recorded in actor profiles.

## 11. Observing Behavior and Accountability Within Evidence Limits

### 11.1. Record What the System Actually Knows

Events should distinguish verified identity, initiator confirmed via delegation mechanisms, and executing service. If a value is merely caller-asserted, never present it as a verified identity.

Illustrative example:

```json
{
  "event_type": "maintenance_export_started",
  "initiating_principal": "account-demo-21",
  "executing_principal": "maintenance-export-service",
  "identity_context_source": "validated_delegation",
  "tenant_ref": "tenant-demo-A",
  "authorization_scope_ref": "scope-demo-09",
  "job_ref": "job-demo-18",
  "result": "accepted",
  "timestamp": "2026-11-20T09:00:00Z",
  "correlation_id": "request-demo-44"
}
```

Values are all mock data. Log `validated_delegation` only when the system genuinely verified delegation context. A trustworthy-sounding field name creates no evidence if backed by self-asserted inputs.

References in logs can still correlate behaviors. Audit stores need appropriate access controls, integrity protection, and retention; they do not become public merely by omitting names or serial numbers.

### 11.2. Anomalous Signals Do Not Prove Human Attribution

Spikes in downloads, network changes, or off-hours activity can prompt investigation. Evaluate alongside context and data quality rather than treating one signal as proof of a specific actor.

One IP address may be shared across devices or users; one account may appear across networks. Identical traces do not prove the same operator. Conversely, differences do not prove two independent actors.

During investigations, state conclusions matching evidence: "the system accepted actions under identity X" differs from "individual X deliberately executed them." Accountability depends on identity mechanisms, account sharing, clocks, log integrity, and compromise status.

Logging requirements must answer specific investigation questions while minimizing unnecessary data. Never expand tracking indefinitely simply because the true operator is unknown.

## 12. Example Response When a Service Identity Is Compromised

Suppose credentials for the history export worker may have been stolen. Models must separate credential-only exposure from process or host compromise.

1. **Determine capabilities:** which interfaces accept the credentials, from where, what scope can they read/write; can they reach admin privileges, logs, or backups?
2. **Contain:** revoke affected credentials, block jobs or access paths per procedure, while preserving appropriate evidence.
3. **Assess impact:** reconcile jobs, output files, data scope, and known events; document unobserved intervals or paths too.
4. **Restore safe conditions:** reissue credentials via trusted flows, fix the leakage root cause, and verify new permissions match scope.
5. **Check state copies:** ensure configs, caches, queued jobs, and backups do not restore old credentials to active status.
6. **Update model:** adjust actor capabilities, controls, requirements, and evidence from lessons learned.

Rotating credentials neither recovers data already read nor deletes already-issued outputs. Inspect each asset and action to determine remaining remediation scope.

With evidence of credential exposure alone, do not assume every host is compromised; without checking processes, do not assume processes remain trustworthy. Record unknowns and handle by impact.

## 13. Maintaining Actor Profiles Across the Development Lifecycle

Profiles are inputs to design and verification, not one-off lists. Revisit actors when:

- Adding partners, integrators, support tools, or user groups.
- Exposing public features, APIs, direct files, or background jobs.
- Granting extra rights to users, admins, or service identities.
- Changing data types, scale, retention, or linkability.
- Test findings, incidents, or evidence refute assumptions about actor capabilities.
- Changing revocation, account recovery, or system recovery mechanisms.

Business owners help define goals and consequences. Architects, developers, and operations provide actual permissions, flows, and configs. Testers translate assumed capabilities into test cases. Security practitioners support threat analysis and control-limit reviews.

Residual risk acceptance must come from authorized decision makers in relevant scope. Having an actor profile or test suite does not constitute acceptance across all data and features.

## 14. Common Mistakes

| Mistake | Consequence | How to Clarify |
|---|---|---|
| Writing generic "hacker" | Unclear which privileges, reachability, and requirements to test | Describe goal, capabilities, initial privileges, and scope |
| Considering only unauthenticated users | Misses account, partner, and service abuse | Add authenticated yet under-privileged or compromised profiles |
| Equating role names with total trust | Users holding right role names operate out of scope | Enforce action, resource, tenant, and condition checks |
| Conflating credential exposure with full host takeover | Wrong control selection and impact conclusions | Separate capabilities and existing evidence |
| Assuming actors do not know references or APIs | Relies on hiding observable details | Test assuming formats and references are known |
| Assuming actors can do everything at once | Loses clarity on scope and control effect | Record specific capabilities, bounds, and combined scenarios |
| Treating log identities as proof of real humans | Attribution exceeds evidence | Separate technical principal, context source, and actual controller |
| Treating strong auth as enough for every action | Can still access wrong resources or open bad privileges | Separate auth, authorization, scale, and lifecycle |
| Leaving profiles unchanged after privilege expansion | New risks rely on outdated assumptions | Tie review triggers to changes and real findings |

## 15. Required Outputs to Make Actor Profiles Actionable

After analysis, the team should produce:

1. **Scoped profile set:** described by goals and access relationships, clearly separating key scenarios.
2. **Capabilities and initial privileges:** what actors control, resources, knowledge, and per-scenario bounds.
3. **Assumptions and evidence:** known facts, items needing verification, and what cannot be concluded from current data.
4. **Threat scenarios:** reachability paths, behaviors, assets, consequences, and risk assessments.
5. **Requirements and tests:** controls enforced at right boundaries, positive/negative cases, states, and alternate paths.
6. **Decisions and maintenance:** owners, authority, residual risks, and review triggers.

Actor models prove valuable when they clarify which security conditions a system must preserve against concrete capabilities. Connecting actor privileges and goals to requirements, architecture, and evidence makes system protection justified and verifiable throughout development.
