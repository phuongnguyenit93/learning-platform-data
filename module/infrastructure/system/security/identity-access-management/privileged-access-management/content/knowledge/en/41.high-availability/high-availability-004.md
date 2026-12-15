# Directory Dependency in High-Availability PAM Architectures

## 1. Why Is the Directory Part of HA Design?

A Privileged Access Management (PAM) cluster with two application servers, a load balancer, and a redundant vault can still stop granting access when the directory service goes down. The reason is that PAM typically needs the directory to authenticate users, look up groups, determine roles, locate service accounts, or check access conditions.

Directory dependency is the reliance of a PAM function on a directory service and the components required to use that service. The directory here may be an enterprise LDAP-capable directory, a domain management system, or an identity source used behind an identity provider. One must not assume all such systems share the same protocol, synchronization mechanism, or behavior when disconnected.

In this lesson, we use a hypothetical enterprise with PAM, a vault, a privileged session gateway, and an enterprise directory. Component names, timings, and policies are illustrative to aid design analysis; they are not configurations of a specific product.

After this lesson, learners can:

- Map which PAM operations truly require the directory and which can continue without live queries.
- Distinguish directory availability, connection path availability, and sufficient freshness of authorization decisions.
- Design a bounded degraded mode that preserves least privilege and revocation capability.
- Define testing, observability, and recovery criteria for directory outages in PAM environments.

## 2. Separating Information Sources in the Authorization Path

### 2.1. Authentication Does Not Equal Privileged Authorization

Authentication answers: "Is this the human or service claiming that identity?" Authorization answers: "Which actions may this identity perform, on which resources, and for how long?"

A user who has logged in successfully may still be ineligible for privileges. The final decision may also depend on directory groups, PAM roles, MFA, device posture, on-call schedules, JIT requests, approvers, and policies on the target account.

Conversely, a running administrative session does not necessarily query the directory on every command. Whether a session continues or terminates when directory connectivity drops depends on architecture and defined policy. That behavior cannot be inferred solely from the "logged in" state.

### 2.2. Sources Cannot Be Arbitrarily Substituted for One Another

| Component | Information or Function Typically Provided | What Must Not Be Inferred |
|---|---|---|
| Directory | Identity, account status, groups, organizational relationships | Having a valid group does not mean a JIT request was approved |
| Identity provider, if present | Federated authentication, MFA, issuing assertions or tokens | An unexpired token does not prove source groups were just updated |
| PAM policy store | PAM roles, grant conditions, limits, resource mappings | PAM policy does not automatically know a directory account was just disabled |
| Vault | Stores and serves secrets per policy, protects keys and history | A healthy vault does not prove the secret requester still holds permission |
| Session gateway | Establishes, monitors, and records administrative sessions | A running session does not prove new privileges were re-evaluated |
| Target system | Enforces actual privileges on server, database, or app | PAM denying new requests does not auto-revoke all privileges existing on targets |

Therefore, HA must be evaluated per business operation: PAM login, JIT request, secret retrieval, session opening, session extension, credential rotation, and privilege revocation.

## 3. Mapping Dependencies Instead of Just Counting Replicas

### 3.1. Direct and Indirect Dependencies

A typical privileged access flow may traverse the following components:

```mermaid
flowchart TD
    U[Administrator] --> P[PAM Portal]
    P --> I[Identity authentication path]
    I --> D[Directory]
    P --> A[Policy and JIT evaluation]
    A --> G[Account and group info]
    G --> D
    A --> V[Vault]
    V --> S[Session gateway]
    S --> T[Target system]
    D --> N[DNS and network connectivity]
    I --> C[Required time and trust]
    V --> R[Directory if target account is domain-joined]
```

The diagram illustrates relationships that may exist; it does not claim every PAM implements this exact chain. The goal is discovering the dependency paths of the real system.

Direct dependencies are obvious: PAM calls the directory to check groups. Indirect dependencies are often missed: the identity provider needs the directory, rotation processes need to change domain account passwords, or DNS resolvers must work to locate directory servers.

### 3.2. Elements to Record in the Map

For each dependency edge, specify:

- Caller and the operation it performs.
- Permitted identity source, domain, or tenant.
- Service name, endpoint discovery mechanism, and network path.
- Protocol, encryption requirements, and server authentication conditions.
- Machine identity or service account used to connect.
- Information read or modified, along with freshness requirements.
- Timeouts, retry counts, concurrency limits, and failure behavior.
- Operational owner, evidence, and testing method.

For example, the line "PAM depends on LDAP" is too vague. A more useful entry is: "PAM authorization evaluator looks up the JIT requester's groups in the enterprise directory; query failure causes new requests to be denied with a dependency error code; the user must not be treated as having empty groups or default permissions."

### 3.3. Finding Common Points of Failure

Two directory replicas can become unavailable together if they share the same DNS, network path, infrastructure zone, or certificate management workflow. Two PAM nodes can also fail together from using a single bind account that just expired.

Therefore, having multiple replicas solves only certain failure modes. Evaluate separately:

| Failure Domain | Example | Design Question |
|---|---|---|
| Server | One directory node stops | Does PAM detect and select another endpoint within acceptable time? |
| Network | PAM site isolated from directory | Is an alternate path permitted and adequately sized? |
| DNS | Service name fails to resolve | Does redundancy still work if DNS fails? |
| Connection identity | Bind account locked or secret changed | Do all nodes fail together even while the directory is healthy? |
| Trust | Certificate or verification material untrusted | Do trust updates work while preserving server identity verification? |
| Data | Groups or account status not yet synced | Replica still answers, yet lacks sufficient data to authorize? |
| Administration | Bad config change deployed everywhere | Are there canaries, config rollback, and independent admin access? |

## 4. Building a Dependency Matrix by PAM Operation

Do not write a blanket statement like "if directory fails, PAM keeps running." Describe which functions run, under what conditions, and what evidence proves it.

| Operation | How It May Depend on Directory | Behavior to Define When Directory Disconnects |
|---|---|---|
| New login | Direct auth or auth via directory-backed system | Reject flows lacking sufficient evidence; allow only dedicated emergency paths |
| New JIT request | Account, group, and grant condition checks | Do not grant newly when mandatory info is missing; use cache only within explicit bounds |
| Credential checkout | Requester auth/authz, account scope check | A healthy vault is insufficient to bypass authorization checks |
| Open new session | Requester identity and target account credential | Check both session permission and target authentication capability |
| Running session | May not require continuous directory queries | Keep, restrict, or terminate per session policy and re-evaluation rules |
| Extend privilege | Re-evaluate conditions and lifetime | Do not auto-extend merely because the initial request was accepted |
| Domain credential rotation | Modify secret in directory and update vault | Defer or fail cleanly, avoiding skew between vault and real account |
| Access revocation | Change status, delete grants, close sessions, or rotate secrets | Track each revocation channel separately; confirm actual impact on target |
| Inventory lookup | Read accounts, groups, owners | May show snapshot with explicit data timestamp; do not use as out-of-policy grant evidence |
| Workload access | Uses machine identity, service account, or domain-linked secret | Evaluate separately; do not automatically apply human-user policies |

The matrix must reflect actual implementation. If a function has not been tested under directory failure, mark it "unverified" rather than assuming independence.

## 5. Connection and Endpoint Failover Design

### 5.1. Topology-Based Endpoint Preference

A design may prefer directory endpoints near the PAM site to reduce latency, falling back to another site when needed. However, a fallback route is meaningful only if verified for firewalls, service names, trust, load capacity, and connection identity permissions.

Do not pick an arbitrary server just because it speaks the same protocol. The standby endpoint must belong to the exact configured identity source. Matching usernames across two domains or two tenants do not guarantee they are the same identity.

When mapping identities, rely on immutable source identifiers together with domain or tenant context. If the system supports account recreation, renaming, or migration, mapping logic must distinguish new accounts from old ones to prevent wrong privilege inheritance.

### 5.2. Multi-Level Health Checks

A successful TCP connection only indicates a service is listening. It does not prove authentication and authorization paths remain usable.

A health checking model can be divided into:

1. Name resolution and connection establishment.
2. Channel protection handshake and server identity verification per config.
3. Authentication of the required service identity.
4. Execution of a small, least-privilege read query.
5. Assessment of end-to-end business capability via separate synthetic tests.

Read checks must avoid collecting excessive personal data and avoid using domain administrator accounts. Synthetic tests must not periodically change real passwords or open production admin sessions solely as health probes.

### 5.3. Distinguishing Auth Errors from Dependency Errors

Separate these cases in internal handling:

- Authentication evidence rejected by the identity source.
- Directory unreachable or timing out.
- Service identity unable to bind or lacking query permissions.
- Unable to verify endpoint identity.
- Query succeeded, yet no matching object found.
- Group query returned incomplete data insufficient for the decision.

A network error is not proof that the user's password is wrong. Blindly retrying user authentication against every endpoint can amplify load and trigger account lockouts depending on directory mechanisms.

External messages may be restricted to avoid leaking account information, yet internal logs and correlation codes must help operations distinguish user mistakes from dependency outages. Never log passwords, tokens, bind secrets, or sensitive assertion contents.

### 5.4. Timeouts and Retries Must Fit Within the Operation Budget

Suppose a JIT request has a 5-second response budget. If each endpoint waits 4 seconds and PAM tries three endpoints sequentially, the user waits past the budget before later steps even start.

In this example, operations might allocate part of the budget to the directory and the remainder to policy evaluation, MFA, or response handling. Concrete figures must be measured through testing; do not take this example as a default configuration.

Principles to apply:

- Set an overall operation deadline and per-call bounds.
- Retry only errors classified as retryable.
- Use backoff, jitter, and concurrency limits to avoid recovery thundering herds.
- Do not let every layer in the call chain retry independently without considering total call multiplication.
- Never use results from an endpoint belonging to the wrong identity source to "save" a request.
- For state-mutating operations, determine the previous attempt's outcome before retrying.

A circuit breaker can shed load off a failing dependency, yet an open breaker must lead to a defined degraded decision. It is not a signal to skip authentication or grant default permissions.

## 6. Directory Responds, Yet Data Is Stale

### 6.1. Availability and Freshness Are Distinct Properties

A replica may answer quickly yet not have received an account disablement change. A cache inside PAM may also contain a recently revoked admin group.

Example:

```text
09:00  PAM snapshot records account A in the operations group.
09:02  A is removed from the group at the authoritative source.
09:03  PAM site loses source reachability and retains only the old snapshot.
09:04  A requests new administrative privileges.
```

If PAM uses the snapshot without checking freshness and policy, revoked access can be re-granted. This risk is not solved merely by adding PAM nodes.

Distinguish at least three timestamps:

- Time of change at the authoritative source.
- Time the replica or synchronizer observed the change.
- Time PAM used that information to make a decision.

A successful query timestamp proves only when PAM read the replica. It does not prove the replica received all changes from the source. If reliable freshness cannot be measured, state that limitation explicitly in policies and test plans.

### 6.2. Caches Need a Usage Contract

Caches should carry source identifier, appropriate version or observation marker, fetch timestamp, validity window, and permitted usage purpose. Do not use a single `directoryAvailable` flag to decide every case.

A cache contract must answer:

- Which data is cached: profile, groups, authorization result, or account status?
- Is the cache for display only, or used for grant decisions?
- Is expiration measured from source read time, decision issuance time, or last access?
- Is cache usage allowed when the source is unreachable?
- Which operations are forbidden when only cached data remains?
- Over which channel can revocation events invalidate the cache?
- What does the system do if the invalidation channel is also disconnected?

In particular, never extend evidence lifetime simply because a cache read succeeded. Extending on access lets stale snapshots live indefinitely during an outage.

### 6.3. Bounding the Stale-Privilege Window

To assess risk, track directory sync lag, PAM sync lag, cache TTL, assertion/token lifetime, re-evaluation intervals, and session termination capability separately.

Do not mechanically add all values into a single formula. Some steps run in parallel, some depend sequentially, and some token or session types are not rechecked by the same mechanism. Build a concrete timeline per access path and measure when stale privilege actually loses effect.

A practical requirement might be: "After a test account is disabled, no new JIT request is accepted past the approved bound; existing sessions are handled per published session policy." This phrasing enables real testing rather than checking only a single TTL setting.

## 7. Degraded Mode and Emergency Access Paths

### 7.1. Design by Operation Risk Level

For high-risk new privilege grants, if mandatory evidence is missing, the decision should be deny. That is fail-closed at the exact authorization point.

However, fail-closed does not automatically mean every running session must drop instantly. Session handling must weigh grant lifetime, observability, revocation requirements, and operational impact. If a session's mandatory control can no longer be met, termination or restriction behavior must be predefined.

Low-risk functions may be permitted to continue, such as viewing system status or reading timestamped inventory snapshots. Do not extrapolate this permission to retrieving secrets, opening sessions, or extending privileges.

### 7.2. Break-Glass Must Avoid Circular Dependencies

An emergency design is useless if every step relies on the failed directory. For instance, emergency accounts sit in the vault, yet both the requester and approver can only log in via that same directory.

Break-glass paths must be designed and tested as independent flows within a defined incident scope. They may use an emergency auth source or product-supported local access mechanism, while still protecting credentials, verifying users, scoping resources, and capturing evidence.

Independence from the directory does not mean independence from all components. If the emergency path still needs the vault, decryption keys, MFA, approval system, or management network, those dependencies must appear in the map and test scenarios.

A break-glass contract must specify:

- Who may activate it and what incident conditions permit activation.
- How identity and approval are verified when normal channels fail.
- Resources, permissions, and maximum duration per use.
- How evidence is protected, recorded, and forwarded when central logging is unreachable.
- How sessions are revoked, credentials rotated, and accounts audited post-incident.

If temporary local logging is used, bound capacity, protect against tampering within system capabilities, and track losses. Having a local log file does not by itself prove intact or complete evidence; verify the collection and post-recovery sync chain.

### 7.3. Example Machine-Readable Policy

The YAML below is solely a learning model expressing intent, not a configuration schema for any specific PAM product:

```yaml
directoryDependencyPolicy:
  identitySource: corp-directory
  newPrivilegedGrant:
    requireAccountEnabledEvidence: true
    requireAuthorizationEvidence: true
    allowCachedEvidenceDuringOutage: false
    dependencyFailureDecision: deny
  existingSession:
    renewalRequiresFreshEvaluation: true
    actionWhenMandatoryControlsUnavailable: restrict_or_terminate
  inventoryView:
    allowSnapshotDuringOutage: true
    showObservedAt: true
  emergencyAccess:
    useDedicatedApprovedWorkflow: true
    requireBoundedPrivilegeAndLifetime: true
    requireAuditEvidence: true
```

The key point is that decisions are split per operation. The field `allowCachedEvidenceDuringOutage: false` in the example does not assert every organization must use the same policy; it explicitly states the choice in this learning scenario.

## 8. Service Accounts and Credential Rotation

### 8.1. The Directory Connection Account Is Also a Dependency

If PAM uses a service account to read the directory, that account needs least privilege and appropriate read scope. Never grant domain admin rights merely to avoid query errors.

Failures to design for include locked accounts, expired secrets, outdated secrets on a PAM node, or directory policy changes. A successful TCP check will not detect these errors.

Rotating the connection account's credential requires coordination between the authoritative source and all consumers. Dual-credential support, transition windows, or atomic updates depend on the product; if unsupported, define a tested cutover procedure and clear recovery plan.

Avoid creating a circular dependency where PAM can only read the directory connection credential after using that very credential to authenticate the read. Breaking the cycle requires system-supported bootstrap and key protection mechanisms with restricted operational access.

### 8.2. Handling Uncertain Outcomes of Password Changes

Domain account rotation is an example that mutates state outside the vault:

```text
1. PAM asks the directory to change the credential.
2. The directory may have already applied the change.
3. The connection drops before PAM receives the result.
4. The vault does not yet know whether the new credential took effect.
```

Blindly retrying or writing the old value back to the vault can worsen state skew. Distinguish "confirmed failed operation" from "uncertain outcome."

Workflows should mark the job for reconciliation, prevent conflicting rotations, and verify state through supported mechanisms. Credentials should be served again only per trustworthy reconciliation outcomes and system policy.

When recovering from an outage, do not launch all delayed jobs simultaneously. Rate-limit execution, prioritize critical accounts, avoid multiple nodes touching the same account, and monitor for account lockouts or auth errors.

## 9. Observability to Diagnose Root Cause Accurately

### 9.1. Metrics per Layer

| Observation Layer | Example Metrics | Diagnostic Value |
|---|---|---|
| Naming and connectivity | Name resolution success rate, connect errors, handshake latency | Distinguish endpoint discovery from directory app errors |
| Service auth | Bind success rate, sanitized error codes by category | Spot service credential or bind permission issues |
| Queries | Latency and success rate by operation, source, site | Identify issues isolated to one endpoint or route |
| Data | Snapshot age and measurable sync lag | Distinguish stale data from lost connectivity |
| PAM decisions | Requests denied due to missing dependency, new grants, renewals | Measure impact on real privileged operations |
| Sessions and vault | Restricted sessions, rotation jobs awaiting reconciliation | Spot lingering consequences after directory recovers |
| Emergency | Break-glass activations, durations, missing evidence | Control usage of recovery paths |

Do not equate login success rate with directory availability. Users mistyping passwords lower that rate even when the directory works normally. Conversely, caches may keep logins succeeding even after directory connectivity has dropped.

An example business SLI could be the fraction of input-valid JIT requests completing the directory check within deadline. The denominator, how valid requests are identified, and exclusion of synthetic probes must be predefined; otherwise metrics across test runs are incomparable.

### 9.2. Logs Must Support Correlation

Each decision should carry a correlation ID linking logs across the PAM portal, authorization evaluator, connectors, and session gateways. Useful fields include identity source, operation type, endpoint or site, error class, data observation timestamp, cache usage, and final outcome.

Store only necessary details, control read access, and enforce log retention. Use internal identifiers or sanitized values rather than raw PII where appropriate. Never use unbounded-cardinality labels such as every username or session ID as metric dimensions.

### 9.3. Alerting by Impact

An alert that "one replica lost connection" may be a redundancy warning. An alert that "all authorization paths at site A failed" carries a different impact. An alert that "new grant decisions are using expired data" is an access-control issue even if users have not filed tickets yet.

A PAM HA dashboard should display directory status, data age, degraded decisions, and impact on sessions or rotations simultaneously. Displaying only running PAM node counts hides most dependency risk.

## 10. Fault Testing in an Isolated Environment

### 10.1. Preparation Conditions

Prepare test accounts, target resources without real data, a dedicated directory group, and evidence collection paths. Record active policies before testing. Inject faults only within authorized scope; the exercises below do not require shutting down production directories.

Each scenario needs initial state, fault simulation method, expected behavior, deadline, evidence, and rollback conditions. Clocks across components must stay sufficiently synchronized to compare timelines.

### 10.2. Suggested Test Matrix

| Scenario | What to Observe | Pass Criteria in Sample Scenario |
|---|---|---|
| One endpoint stops responding | Endpoint switchover and total op time | Uses right identity source; completes or denies within deadline |
| PAM site loses all paths to directory | Login, JIT, and renewal decisions | No new grants without mandatory evidence; returns correlated dependency error |
| Directory responds slowly | Queues, timeouts, retries, PAM resources | Load bounded; requests do not hang indefinitely |
| Bind account becomes invalid | TCP check vs actual query results | Detects service-layer failure; does not blame user passwords en masse |
| Endpoint has invalid trust | Connection decision and logs | Does not downgrade verification to proceed |
| Replica has not received group change | New privileges after source revocation | Behavior within published freshness bounds and revocation window |
| Cache expires during network outage | Evidence lifetime and JIT decision | Cache does not auto-extend on reads |
| Running session during directory outage | Re-evaluation, renewal, monitoring | Complies with approved session policy; no privilege expansion |
| Disconnect mid-rotation job | Vault, target, and job state | Recognizes uncertain outcome; reconciles before proceeding |
| Directory recovers | Surge load, reconciliation, revoked access | No backlog stampede; no unintended restoration of old access |
| Break-glass during directory loss | Dependency independence, scoped rights, audit | Access within approved bounds with complete evidence and post-review |

Fault testing must include both immediate errors (connection refused) and non-responsive hangs (packet drop). These two failure modes can yield very different timeout, queuing, and endpoint-switching behavior.

### 10.3. Revocation Window Measurement Exercise

Execute with a test identity and a verifiable privilege:

1. Assign the test group eligible for a JIT request and confirm normal flow.
2. Record data fetch and authorization timestamps in PAM.
3. Remove the account from the group at the authoritative source, recording time and evidence.
4. Test new requests sequentially across planned PAM nodes or sites.
5. Simulate one site reading only an old replica or stale cache.
6. Measure the last time the new privilege was still granted and the first time it was consistently denied.
7. Check sessions existing prior to revocation separately; do not use session results as a substitute for measuring new grant issuance.
8. Revert test data and save sanitized results.

If replica freshness cannot be measured, state that clearly in the results. Do not conclude "instant revocation" from one successful test on a single node.

## 11. Runbook for Directory Incidents Affecting PAM

### Phase 1: Determine Scope

Identify affected sites, identity types, and operations. Determine whether the directory, identity provider, network path, DNS, bind account, or trust was the first failing layer. Compare new user logins, existing sessions, JIT requests, and rotations to avoid lumping every symptom into one cause.

Prefer low-impact read checks. Never repeatedly test real user credentials to probe service health, and never record secrets in diagnostic tools.

### Phase 2: Maintain Approved Operating Mode

Activate degraded mode if entry conditions apply. Uphold limits on new grants, evidence lifetimes, and sessions. If break-glass is required, use the dedicated tested procedure with accountable owners and corresponding evidence.

Incident remediation does not include arbitrarily disabling MFA, skipping certificate checks, allowing all groups, or extending tokens to reduce errors. Such changes alter the authorization model and must be handled as authorized policy changes.

### Phase 3: Restore Connectivity and Verify Data

Restore service paths, verify correct identity source, query permissions, and trust conditions. Then verify group data, account status, and revocation changes that occurred during the outage.

A green health check is not enough to reopen all flows. Test a representative business operation and check that evidence being used meets freshness bounds.

### Phase 4: Reconcile Backlog

Reconcile rotation jobs with uncertain outcomes, expired JIT requests, issued grants, running sessions, and local logs. Never restore an old vault snapshot to fix auth errors without knowing actual credentials in the directory.

Drain backlogs at a rate-limited pace, enforce a single owner per state-mutating job, and watch for account lockouts. Revoke break-glass paths after normal flows are verified, rotate credentials per procedure, and complete post-incident review.

### Phase 5: Record Evidence for Improvement

Save a timeline covering outage start, detection, mode transition, connectivity recovery, data recovery, and reconciliation completion. Record the time the system could respond separately from the time it had sufficient evidence to authorize safely.

## 12. Comprehensive Scenario

A hypothetical organization has two PAM nodes at site A, one node at site B, and directory replicas at both sites. Sample policy requires checking account status and group conditions for every new JIT grant; no cache usage during outages for new privileged grants.

During an incident, site A loses connectivity to the directory. The PAM portal still renders the login page because application nodes remain up. Inventory snapshots remain viewable with observation timestamps. New JIT requests at A are denied with a dependency error code. Existing sessions are handled per session policy, while extension requests require re-evaluation and are not automatically accepted.

Site B can still reach the directory, yet before shifting users to B, the operations team verifies routing, capacity, matching identity source, and that revocations are accurately reflected. Switching sites must not turn into using a stale replica to bypass a disabled account.

A domain-account rotation job at A is interrupted after sending the change request. The job is flagged for reconciliation instead of immediate retry. After directory recovery, the system verifies the actual credential, updates state via supported mechanisms, and only then resumes the rotation schedule.

The lesson from this scenario is that PAM HA has at least three outcomes to measure separately: interface still reachable, administrative operations still executable, and privileged decisions still meeting control requirements. They do not always happen together.

## 13. Self-Check Questions

1. Why does adding PAM nodes not fix a shared bind account failure?
2. Does a single successful group query prove the group has updated across every replica?
3. Why must a directory error not be logged internally as a wrong user password?
4. What must be known before permitting cache usage to grant JIT during an outage?
5. Why must preserving existing sessions and issuing new grants have two separate policies?
6. Which break-glass path still fails if the approver can only log in through the failed directory?
7. When a password change request gets no response, why can you not conclude the change did not happen?
8. After all endpoints turn green, which data and states still require reconciliation?

To answer well, pick a concrete PAM operation, state its evidence sources, freshness bounds, decision when data is missing, and verification method on the target system. That is the foundation for turning directory dependency from a hidden assumption into a testable part of HA architecture.
