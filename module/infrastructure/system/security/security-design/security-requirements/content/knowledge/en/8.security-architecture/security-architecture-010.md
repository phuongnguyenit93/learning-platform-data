# Security dependency

## 1. What is a security dependency?

A **security dependency** is a relationship in which a component's ability to meet its security objectives relies on the correctness, trustworthiness, configuration, or availability of another component, service, or process.

For example, an API allowing only authorized users to download records may rely on identity verification, the current permission source, record–tenant mappings, file storage, and decryption key permissions. If one dependency fails or is controlled, the API appearing technically healthy does not prove data is protected.

Security dependencies also exist outside the request path. Systems may rely on secret stores at startup, pipelines at deployment, configuration sources during permission changes, logs during investigation, and special accounts during recovery.

Therefore, this lesson uses a broader concept than software libraries. Libraries and packages are one group of dependencies to manage, yet do not cover all conditions an architecture must trust to preserve confidentiality, integrity, and availability.

The goal of dependency analysis is to determine:

- Whom does the component rely on, and to protect which properties?
- What happens if the dependency is unavailable, slow, returns wrong data, or is compromised?
- Are there fallback paths, and which safety conditions do those paths keep?
- Who manages permissions, configurations, versions, and lifecycle of the dependency?
- What evidence verifies requirements, both in normal operation and under failure?

## 2. Distinguishing functional dependencies from trust dependencies

### 2.1. One dependency can affect multiple properties

| Relationship | Question to ask | Example |
|---|---|---|
| Functional dependency | Without that component, can the operation execute? | Without the file store, content cannot be read |
| Trust dependency | If that component returns wrong results or is controlled, is the security goal lost? | Permission source mis-grants allow out-of-scope user reads |
| Administrative dependency | Who can change trusted identities, code, policies, or data? | Deployment account modifies code running with production read rights |
| Recovery dependency | When primary systems are lost, what is needed to restore right permissions and data? | Backup decryption keys, recovery identities, and related configs |

For example, an authorization service outage can reduce availability. That same service returning a wrong allow decision can cause unauthorized disclosure or tampering. Setting uptime targets alone does not cover correctness risks.

Similarly, an audit store may not sit on every normal read path, yet is a dependency for investigation capability. If policy requires saving evidence before a critical action, it also becomes a dependency of that action.

### 2.2. Verified identity does not mean every output fits purpose

Verifying the source tells which dependency produced the result per chosen mechanism. It does not prove the dependency is properly configured or uncompromised.

For example, a worker receives a message from a valid source yet with wrong data scope inside the message. If the worker checks only provenance without verifying contracts and needed resource relationships, the system can still process out of scope.

Requirements must distinguish source authentication, integrity, valid content, and business permissions. Do not collapse all of them into "internal services are trusted".

## 3. Dependency groups to include in architecture

| Group | Examples | Affected goals or assumptions |
|---|---|---|
| Identity and credentials | Identity source, verification keys, certificates, session re-issuance | Authenticity, account lifecycle, and revocability |
| Authorization and policy | Permission service, roles, tenant links, ownership metadata | Right subject, action, object, and scope |
| Keys and secrets | Key service, secret store, recovery material | Confidentiality, integrity, crypto operation rights, and decryptability |
| Data and processing | Databases, file stores, caches, search, queues, workers | Accurate relationships, data isolation, state, and resource costs |
| Configuration and core infra | Service discovery, name resolution, config sources, time | Connecting to right targets, expiration checks, and policy decisions |
| Observability and evidence | Logs, event sinks, alerts, reconciliation | Detection, investigation, and accountability within evidence scope |
| Code, packages, and delivery | Source code, libraries, build tools, artifact stores, signing, release | Integrity and provenance of running software |
| Administration and operations | Privileged accounts, approval workflows, support tools | Ability to open rights, alter configs, and bypass main flows |
| Recovery and third parties | Backups, fallback key sources, recovery identities, outsourced services | Restoring exact state, bounding dependencies, and accountability |

Not every group requires a separate product. What matters is identifying relationships and controllers, even when multiple roles reside in one component.

A shared component can aid consistency yet widen blast radius when broken or compromised. That concentration must be evaluated, not recorded merely as an implementation detail.

## 4. Modeling dependency relationships

### 4.1. Clarifying edge semantics in diagrams

In the following diagram, an arrow from A to B means A uses or needs B to fulfill a stated condition. It is not an attack-direction diagram.

```mermaid
flowchart LR
    U[User] --> A[Record API]
    A -->|Verify identity per design| I[Identity and verification source]
    A -->|Current permissions| P[Policy and relationship source]
    A -->|Read permitted content| O[(Record store)]
    A -->|Scoped decryption operations| K[Key management service]
    A -->|Record evidence for specified actions| J[(Durable event sink)]
    J --> L[(Monitoring and audit store)]
    A -->|Config and expirations| C[Trusted config and time source]
```

An arrow to the identity source does not necessarily mean every request calls it online. Some designs verify locally using trusted, still-valid material; others require online queries. Document exact paths, caches, and expirations for the examined architecture.

Administrative dependencies must be shown separately or annotated. For instance, pipelines can change API code and ops accounts can change key policies. These relationships have impact even if absent from the record-download path.

### 4.2. Considering direct, indirect, and trigger conditions

The API may directly use the authorization service. That service in turn relies on a database, service identities, configs, and time sources. If indirect dependencies can corrupt decisions, include them in analysis at an appropriate depth.

Expanding diagrams to every internal detail of every vendor is unnecessary. Dependency boundaries and contracts can be used alongside assumptions, evidence, and uncontrollable portions. However, do not omit high-impact relationships merely because they sit behind a third-party interface.

Some dependencies trigger only on fresh logins, key rotations, grants, startup, deployments, or recovery. Test these cases separately; normal running traffic can hide dependencies untested at restart.

### 4.3. Identifying common points of failure

Two service replicas may share one admin account, one config source, or one key store. They help handle certain isolated failures yet can fail together when the shared dependency is affected.

For integrity, multiple replicas reading the same wrong policy do not produce right decisions. For recovery, if backups and primary systems can both be deleted by one identity, actual independence differs from initial intent.

Therefore, distinguish replica count from fault-domain and admin-domain independence. Evidence must tie to the concrete scenarios needing protection.

## 5. Documenting dependency contracts

A list of service names is insufficient to specify behavior. Each critical dependency should have a clear security and operational contract.

| Field to record | Questions to answer |
|---|---|
| Consumer and owner | Who uses it, who operates it, and who owns risk decisions? |
| Purpose and properties | Does this serve authn, authz, secrets, evidence, or recoverability? |
| Trusted source and interface | Which endpoints, identities, configs, or verification materials are accepted? |
| Permissions and data | What rights does the caller identity have; what info transits or is stored? |
| Output contract | Required fields, scope, status, version, and expiration? |
| Failure behavior | What do timeouts, missing data, wrong outputs, or unverifiable results cause? |
| Caching and staleness | What may be reused, for how long, and per which time source? |
| Resource budgets | How are latency, retries, concurrency, and capacity bounded? |
| Changes and revocation | Who rotates keys, rights, configs, versions; when do effects reach consumers? |
| Bootstrap and recovery | What is needed to fetch dependencies in a clean environment or primary outage? |
| Evidence and gaps | Tests, configs, drills, and what remains unverified? |

Never put real secrets into contracts. Identifiers and architecture details can also be sensitive, so contract read permissions must be appropriate.

Conceptual example, not configuration for a specific product:

```yaml
dependency_id: DEP-AUTHORIZATION
consumer: project_record_api
purpose: authorize_current_subject_action_resource_scope
owner: authorization_service_owner
trust:
  source_identity: verified_service_identity
  response_scope_binding: required
  response_schema_validation: required
failure_policy:
  missing_or_invalid_decision: deny_or_wait
  stale_decision: follow_approved_freshness_limit
  default_allow: prohibited
security_change:
  revocation_behavior: end_to_end_verification_required
recovery:
  bootstrap_dependencies: explicitly_documented
evidence:
  - wrong_scope_response_tests
  - timeout_and_stale_decision_tests
  - effective_service_permissions_review
```

The record describes intent. Having fields like `verified` or `required` does not prove controls exist; link to evidence for the relevant version and configuration.

## 6. Designing behavior when dependencies fail

### 6.1. More than just up or down states

| Situation | Risk if handled without conditions |
|---|---|
| Unreachable or timeout | Auto-allowing operations, using defaults, or holding resources too long |
| Missing, wrong-type, or mismatched output | Misinterpreting as an allow decision |
| Stale data returned | Continuing to accept revoked rights or rotated keys |
| Unverifiable source or identity | Trusting another party's output or redirected endpoint |
| Compromised or misconfigured dependency | Accepting seemingly valid outputs causing off-target decisions |
| Overload, quota exhaustion, or heavy retries | Amplifying disruption, cost, and load propagation to other components |
| Partial operation already took effect before error | Duplicate execution, lost evidence, or misreported status |

Classifying failures helps set specific behaviors. A wrong-scope response must not be treated simply as a network error to retry infinitely or fall back to broader permissions.

### 6.2. Fail-closed and conditional degradation

**Fail-closed** in a permission decision means not executing a protected action when allowance conditions are unmet. **Fail-open** means continuing to allow despite mandatory conditions remaining unverified per design.

Not every failure must halt the entire product. Public or independent functions still meeting conditions can stay up while delaying actions needing the missing permission source. This is conditional degradation, needing per-flow documentation.

Using stored verification info or still-valid decisions is not inherently fail-open. If contracts permit, source and integrity are confirmed, scope matches, and expiration holds, the system retains basis. Once those conditions lapse, never extend validity merely to stay up.

### 6.3. Caching is a staleness decision

For permission caches, know which subject, action, object, tenant, and conditions the decision covers. Freshness origins need a trusted source; retries or cache reads must not reset an old decision's age.

If revocation must take effect within a defined timeframe, include change propagation, cache TTL, tolerated clock skew, and enforcement points still using stale data. Setting a TTL alone does not prove full-flow compliance.

For keys, secrets, or decrypted data held in memory, consider scope, memory-read exposure, lifetime, and revocation impact. Do not apply one cache policy across all dependency types.

### 6.4. Timeouts, retries, and uncertain outcomes

Set end-to-end budgets, per-call timeouts, retry counts, and concurrency limits. Retrying across multiple tiers can multiply call counts if uncoordinated.

Timeouts do not prove recipients skipped execution. For actions with side effects, use deduplication or proper reconciliation. Correlation IDs aid tracing yet do not create single-use or anti-duplication semantics.

Circuit breakers stopping calls to consistently failing dependencies can protect resources. However, fallback paths after tripping must preserve permission conditions; never switch from "cannot call permission service" to "allow everyone".

## 7. Dependency behavior example for the record API

In the example, the API serves tenant-scoped data, requires accurate permissions, and has an audited export flow. Options below only illustrate contract design, not mandatory configs for every system.

| Dependency or situation | Behavior to specify | What must be verified |
|---|---|---|
| Identity source unreachable | New logins and requests holding valid proof may differ per chosen verification mechanism | Never issue new identities lacking proof; stored material used only within remaining validity |
| Permission source slow or failing | Use still-valid decisions if policy allows; otherwise deny or wait | Never borrow decisions of other subjects/resources or extend infinitely |
| Key service fails to decrypt | Do not return protected content or fall back to plaintext storage or shared default keys | Error paths do not open data; side-effecting ops stay consistent |
| Central audit store interrupted | If an approved durable sink exists, hold events within limits then forward | Protect source, capacity, latency, and stop conditions when guarantees fail |
| Mandatory durable sink fails to write | Actions requiring prior logging, like starting export, must not return content if unlogged | No false successes or undetected event loss |
| Bad source config or verification info | Reject under-qualified configs/results; use prior version only if policy still permits | Never drop source or connection checks to bypass errors |
| Time source fails conditions | Handle time-bound decisions per trusted design and approved skew | Never unintentionally extend sessions, rights, or decisions via bad time |
| Secret store unavailable at startup | Use designed bootstrap or recovery plan, never invent shared secrets | Clean-environment startup keeps exact identities and rights |

When the central audit store is interrupted yet events still write durably at a protected source, evidence state differs from total event loss. Contracts must distinguish the two instead of lumping them into "logging up" or "logging broken".

If temporary storage sits inside a domain assumed fully controlled by an actor, assess trust in remaining evidence. Durable writes address certain data-loss failures, not every evidence-tampering capability.

## 8. Turning analysis into security requirements

The thresholds below are **illustrative values of a hypothetical project**, to be selected by impact, enforceability, and applicable policies.

| ID | Requirement | Acceptance criteria |
|---|---|---|
| SD-01 | Every critical security dependency must have an owner, purpose, rights, data, output contract, failure behavior, cache rules, and recovery plan before opening related flows. | Reconcile actual flows and configs against records; dependencies missing conditions are not considered assessed. |
| SD-02 | Consumers must verify dependency provenance and identity per policy; call permissions and sent data must be scoped by task and environment. | Test wrong sources, wrong identities, other environments, and out-of-task actions; no results or rights open against conditions. |
| SD-03 | Permission results must match request subject, action, object, and tenant, include required fields, and be valid; missing, wrong, or unverifiable results must not default-allow. | Test scope swapping, stale results, missing fields, unsupported versions, and invalid responses; no out-of-scope data or side effects. |
| SD-04 | Permission decisions cache at most 30 seconds from a trusted issuance mark; revoked rights must stop being accepted within 60 seconds across managed enforcement points. | Test before/after marks, multiple cache points, source errors, and permission changes; never reset decision age on reads or retries. |
| SD-05 | In the illustrative flow, each permission-source call takes at most 200 ms, up to 2 attempts per request; API has an 800 ms end-to-end limit with defined termination behavior. | Induce slowness, timeouts, and repeat errors; measure attempt counts and timestamps, without uncontrolled load or post-timeout permission opening. |
| SD-06 | When decryption cannot run or exact key/version in scope is unresolved, the system must not return plaintext, switch to plaintext storage, or use a broader default key. | Test missing key permissions, wrong versions, and service outages; no security-lowering paths to keep operating. |
| SD-07 | Before returning export contents, mandatory events must write to an approved durable sink; if central store is down, forwarding queues stay within capacity and chosen 15-minute delay limit. | Fail writers and receivers, fill buffers, check outcome reconciliation; never return content missing mandatory logs, never silently drop events. |
| SD-08 | Secret stores, service rights, and recovery material must separate by task; never spread broad credentials across components or log them in logs, traces, and errors. | Check effective permissions, credential delivery paths, and ops outputs with test data; subjects obtain no unauthorized secrets. |
| SD-09 | Resolution, connection, or config failures must not cause dropping source checks, dropping connection-info checks, or accepting arbitrary endpoints to keep functions up. | Redirect to unauthorized sources, corrupt configs, and induce connection errors; flow keeps exact trust contract. |
| SD-10 | Monitoring must distinguish unavailable, slow, wrong/mismatched results, stale data, and collection loss; events must omit secrets or out-of-purpose plaintext. | Induce each error type in test scope, inspect metrics, alerts, investigation correlation, and logged fields. |
| SD-11 | Bootstrap and recovery plans must define ordering for identities, configs, secrets, keys, data, and rights; reapply effective revocations before serving related resources. | Drills from clean environments and old backups; no circular dependencies on missing components, no restoring removed rights. |
| SD-12 | Changes to dependency versions, trusted sources, rights, providers, or failure contracts must undergo consumer impact analysis and re-verification of affected evidence. | Change records link to flows, requirements, tests, and configs; never reuse old results for changed assumptions. |

SD-05 is a budget for the illustrative flow, not a promise that every business request succeeds in 800 ms. Define start/end marks, cancellation or wait-end behavior, and how potentially executed dependency operations are reconciled.

SD-07 needs concrete policies when hitting capacity or delay bounds, such as stopping evidence-requiring actions before limits break. Do not keep exporting and drop old events to free queues while claiming audit requirements pass.

SD-09 protects trust basis under failure, yet does not prove a valid source is uncompromised. Risks at the source itself still require narrow rights, change management, observability, and appropriate decisions.

## 9. Dependencies and end-to-end service capability

### 9.1. Many good components do not guarantee a good flow

Suppose a flow always requires three online dependencies, each with hypothetical 99.9% availability in the same measurement window. If availability events are independent and all three are mandatory, a simple model yields:

```text
0.999 × 0.999 × 0.999 = 0.997002999
Equivalent to about 99.7003% for the three-dependency combination alone.
```

This is only a calculation example, excluding the API itself or other components. Never apply mechanically when caches, fallback paths, common dependencies, differing request sets, or differing success definitions exist.

The takeaway is that end-to-end targets must be evaluated per flow and real conditions. One cannot simply pick the highest commitment among individual dependencies to claim for the entire system.

### 9.2. Redundancy must be independent for the examined scenario

Two processing zones may still share one permission source, admin account, or config. Two stores may rely on the same unusable key. Multiple replicas do not eliminate that common failure point.

Specify the failure classes to resist: machine loss, zone loss, config bugs, accidental deletes, account compromise, or altered decision sources. Redundancy effective for one class may fall short for another.

Fallback paths must also preserve security semantics. Do not switch from a current-permission service to a source knowing only default roles without assessing scope, staleness, and allowance conditions.

### 9.3. Narrow rights help reduce propagation

Identities calling dependencies should hold only permissions needed for the flow, on the exact resources and environments. A data-decrypting service does not inherently need rights to change key policies, delete history, or open user permissions.

If a dependency is compromised, its data scope, permissions, and network reach decide propagation potential. Separation of duties, admin-path controls, and data minimization narrow impact, though they do not eliminate all risk from trusted sources.

## 10. Bootstrapping and recovery: where circular dependencies surface

### 10.1. Identifying bootstrap cycles

For example, the identity service needs bootstrap keys from the secret store, while the secret store requires an identity issued by that very identity service. While running, in-memory cached material can mask the problem. When recovering from a clean environment, both may fail to start.

```mermaid
flowchart LR
    I[Identity service] -->|Needs bootstrap material| S[Secret store]
    S -->|Requires yet-unrestored identity| I
```

Not every cycle in a diagram is a deadlock. Check ordering, pre-existing material, usage conditions, and real initialization steps. Yet an unaddressed critical cycle is a gap needing resolution.

### 10.2. Setting clear bootstrap anchors and recovery paths

Designs may need an initial trust anchor, recovery identity, or bootstrap material protected outside the failed path. Specify who uses it, governance source, scope, expiration, and reconciliation.

This does not mean creating a shared all-powerful secret stored where anyone can read it. Emergency capabilities remain high-impact security dependencies needing governance and verification.

Recovery ordering must consider configs, identity sources, permissions, secret stores, keys, data, queues, and evidence. Some parts recover in parallel; prerequisite parts must proceed in exact order.

### 10.3. Restoring data must not unintentionally restore old permissions

Backups may contain formerly valid role links, credentials, jobs, and results since revoked or expired. A trusted source is needed to reapply current decisions before serving related resources.

Data recovery-point objectives do not justify re-granting removed privileges. If security requirements demand preserving revocation effectiveness, architecture needs sources and processes to comply even when business data restores to an earlier mark.

**RTO** is the scenario-based functional recovery time target; **RPO** is the data recovery point target. When measuring, count until functions work with accurate data and accurate permissions—not just when hosts or databases finish booting.

Drills from a clean environment differ in value from restarting a component retaining caches and credentials. Evidence plans should distinguish the two cases.

## 11. Code, deployment chains, and providers

### 11.1. Software dependencies are part of the trust architecture

Libraries, build tools, package sources, runtime images, artifact stores, and pipelines can all affect executed code. A component lacking direct data-read rights can still create major impact if it can alter code running with those rights.

Requirements should identify accepted sources, artifact versions or identifiers, provenance/integrity verification, build-tool permissions, and how changes reach environments. A Software Bill of Materials (SBOM) helps identify components yet does not prove running artifacts match the list or lack issues.

Version pinning helps control changes, not prove the chosen version is safe. Signatures verify source per key-holding mechanisms, not prove signed content fits purpose or signers are uncompromised.

Vulnerability findings must be assessed by usage path, reachability, and impact, then tied to remediation, evidence, and suitable deadlines. Never treat zero tool alerts as concluding all security dependencies are safe.

### 11.2. Evaluating third-party contracts

For external services, know which parts they run, what data they hold, what permissions they have, how lifecycle and revocation work, failure behavior, and verifiable evidence.

Service-level agreements address only part of the picture. Examine output correctness, data isolation, change governance, support permissions, data export or recovery capabilities, and fallback paths when needed.

Outsourcing does not eliminate product risk. It may reduce one workload while adding centralized dependencies or data recipients. Unobservable parts must be recorded as assumptions and residual risk, not assumed verified.

## 12. Verifying dependencies against contracts

### 12.1. Test scenario matrix

| Scenario | What to observe |
|---|---|
| Valid, right-scoped output | Qualified subjects complete functions properly |
| Wrong subject, action, tenant, or resource | Consumer does not apply decisions to other requests |
| Timeout or unreachable | Budgets and retry counts hold; no auto-opening permissions |
| Missing, wrong-version, or invalid output | Insufficiently substantiated data is not interpreted as allow |
| Stale data and recently revoked rights | Caches and enforcement points keep staleness and revocation bounds |
| Wrong source or connection config | Never skip verification or accept arbitrary sources |
| Recipient executed yet caller lost response | No duplicate effects outside rules; uncertain states reconcile |
| Audit writer or sink failing | Distinguish durable write, delayed forward, and lost evidence; exact stop conditions |
| Exhausted buffers or heavy retries | Resource limits and load shedding keep security conditions |
| Clean environment lacking primary systems | Feasible bootstrap order and recovery sources with exact permissions |
| Old backup before revocation | Do not reactivate removed identities or rights |

Failure tests should run in controlled scope and environments. Test data must suffice to spot disclosures or scope swaps without putting real secrets into test harnesses.

### 12.2. Checking both providers and consumers

Testing that a permission service returns right answers does not prove the API consumes them properly. The API might drop fields, reuse another request's decision, or scope caches wrongly.

Conversely, testing an API against a compliant mock does not prove real sources hold right permissions, configs, and lifecycles. Link evidence across boundaries and clearly state environmental representativeness.

Against a fully compromised source, consumers may be unable to distinguish a wrong output still meeting all formal checks from a trusted source. Record this limit in models, narrow rights and impact, monitor changes, or add substantiated boundaries when risk demands.

Tests must inspect stored state, content, and evidence—not just response codes. Returning an error after sending data or committing changes is not safe behavior.

## 13. Change management and common mistakes

Changing endpoints, verification keys, permissions, output formats, cache durations, data locations, providers, or recovery methods can invalidate old assumptions. Update affected models, requirements, and evidence.

Separate current, target, and transition designs. When two versions coexist, check interoperability, old data, and rollback paths. Toggling a flag or config does not auto-revoke created results, sessions, or jobs.

| Mistake | Issue | Clarification |
|---|---|---|
| Listing libraries only | Misses identities, rights, keys, configs, and recovery | Inventory by security properties and lifecycle |
| Getting a reply means dependency works right | Output may be out of scope, stale, or from a compromised source | Check provenance, contracts, expirations, and trust limits |
| Timeout allows pass-through to avoid disruption | Loses action safety conditions | Set per-flow behavior and substantiated degradation paths |
| Cache hit counts as fresh data | Can prolong revoked rights | Keep trusted freshness marks and verify end-to-end |
| Retrying many times increases reliability | Can amplify load or duplicate side effects | Set budgets, counts, deduplication, and reconciliation |
| Multiple replicas mean independent | Shared admin, keys, or configs remain common failure points | Examine fault and admin domains per scenario |
| Durable writes mean unalterable | Durability and actor-tamper integrity are different properties | Check permissions and evidence protection boundaries |
| Recovery reuses all old permissions | Can resurrect removed credentials | Reapply current decisions before serving |
| Signatures or SBOM suffice to trust software | Does not prove right content or uncompromised pipelines | Link provenance, deployment rights, review, and runtime evidence |

Business owners define impact and limits. Architecture, dev, ops, and security jointly define contracts and plans. Testers turn failure conditions into evidence; authorized decision-makers decide residual risk.

## 14. Required deliverables of security dependency analysis

Teams need to deliver:

1. **Dependency model:** direct, indirect, administrative, and recovery, with clear edge meanings.
2. **Contracts:** identities, permissions, data, trusted sources, outputs, staleness, and failure behavior.
3. **Risk scenarios:** unavailable, slow, wrong, stale, compromised, overloaded, and lost evidence.
4. **Enforcement requirements:** allowance conditions, time/resource bounds, fallback paths, and stop points.
5. **Lifecycle plans:** bootstrap, change, revocation, migration, rollback, and recovery.
6. **Evidence:** valid cases, wrong scope, failures, uncertain outcomes, common failure points, and clean environments.
7. **Decisions:** owners, vendor responsibilities, gaps, and properly authorized accepted risks.

Security dependency analysis clarifies what the architecture relies on to uphold safety goals. When every relationship links to risks, requirements, and evidence, teams can decide how the system continues or stops under exact conditions, rather than letting one dependency's failure silently break protection across the flow.
