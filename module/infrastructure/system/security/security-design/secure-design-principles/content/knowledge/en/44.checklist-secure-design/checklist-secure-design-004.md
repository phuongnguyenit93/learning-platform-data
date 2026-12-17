# Attack Surface and Complexity Checklist

## 1. Purpose: Reducing attack paths and risky complexity

A system can be deployed with many security technologies and still leave unprotected access paths: test endpoints left open, workers running under admin roles, object storage with public URLs, dependencies executing privileged scripts, or policies interpreted differently across services. The problem often stems not merely from lacking a tool, but from an **overly wide attack surface** and **too many hard-to-control states and interaction paths**.

**Attack surface** is the set of points, interfaces, resources, behaviors, and boundaries through which a subject can act to reach protected assets. It includes not only public APIs, but also internal interfaces, queues, file parsers, network egress, access keys, operational tools, build pipelines, plugins, and previously granted capabilities.

**Complexity** is the difficulty of understanding, predicting, verifying, and safely operating a system’s security behaviors: numbers of components, protocols, secondary paths, policies, exceptions, distributed states, dependencies, configurations, and error-handling branches. Some complexity is **essential** to the business domain; other parts are **accidental complexity** caused by multiple paths doing the same work with differing controls.

The two concepts are related yet distinct:

- A system with few endpoints can still have a large attack surface if one endpoint can run arbitrary commands or access all tenants with broad credentials.
- A multi-service system is not inherently less secure; services with narrow permissions, clear contracts, and thorough tests can shrink blast radius.
- A small monolith may be easier to review than many microservices yet remain dangerous if every feature shares a DB admin account.
- Adding a defense-in-depth layer can make architecture more complex while still **lowering overall risk**, if the new layer’s responsibility is clear and creates no bypasses.
- Deleting components in a way that removes mandatory controls is not safe simplification.

This topic belongs to the **Checklist secure design** chapter of the module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**. It applies **least privilege, secure defaults, defense in depth, fail-secure error handling, trust boundary identification, attack-surface reduction, and pre-implementation architectural decision reviews**.

### 1.1. Learning objectives

After this lesson, learners can:

1. Inventory attack surfaces by **assets, actors, entry points, trust boundaries, and paths to side effects**, not just port lists.
2. Identify unnecessary interfaces, overly broad permissions, and secondary access paths missing equivalent protections.
3. Evaluate complexity involving **security policies, dependencies, state, configurations, rollouts, and recovery**.
4. Apply the checklist by risk level, distinguishing **verified with evidence / unverified / confirmed violations**.
5. Choose measures to **eliminate, restrict, isolate, consolidate, or monitor/control** without breaking security invariants.
6. Produce auditable decisions: owners, evidence, residual risks, release criteria, and re-review triggers.
7. Write negative tests proving an attack path is truly closed, not merely hidden from the UI.

### 1.2. How to use this checklist

This is not a scorecard replacing threat modeling, penetration testing, or approval workflows. Use it at **initial design, architectural changes, security-impacting pull requests, pre-rollout, and service decommissioning**.

For each check item, record one of four statuses:

| Status | Meaning | Action |
| --- | --- | --- |
| **PASS — verified** | Evidence exists for the evaluated scope/version | Save evidence link and review date |
| **FAIL — confirmed** | Confirmed invariant violation or non-working control | Block risky scope, remediate, and retest |
| **UNKNOWN — pending** | Insufficient data to conclude | Assign owner, define verification check, and set release gate if mandatory |
| **N/A — justified** | Truly inapplicable to current scope | Record rationale and what conditions would make it apply later |

**Never mark PASS merely because “a fix is planned” or “no incident has occurred yet.”** An `UNKNOWN` affecting a mandatory invariant may need to be **BLOCKED** before production; it cannot be turned into unapproved risk acceptance.

## 2. Starting point: assets, invariants, and review scope

An attack-surface checklist makes sense only if you know what the system protects and who can reach it.

### 2.1. Minimum asset table

| Category | What to record | Example |
| --- | --- | --- |
| Data | Type, classification, tenant/owner, storage locations, and copies | Customer info, invoices, exports, backups |
| Actions | Read, update, approve, export, delete, edit permissions | `invoice.export`, `member.grant_role` |
| Subjects | Users, admins, partners, workloads, CI, schedulers | `viewer`, `export-worker-sa` |
| Identities/secrets | Tokens, sessions, certs, keys, service accounts | API credentials, DB roles, signing keys |
| Entry points | HTTP/RPC, webhooks, messages, file imports, CLIs, admin | Public API, consumers, batch jobs |
| Control plane | Where code, policies, IAM, routing, schemas change | Policy registry, CI/CD, cloud IAM |
| Resources | DBs, buckets, caches, queues, indexes, logs, KMS | Private object storage, audit store |
| External components | IdP, email providers, SDKs, SaaS, registries | Identity service, notification service |

Each entry should record **owner, environment, actual access paths, related permissions, and evidence source**. A non-public service can still form a critical attack path when invoked by a compromised workload.

### 2.2. Writing verifiable invariants

Multi-tenant SaaS application example:

~~~text
INV-01: Tenant A user cannot read/modify/export tenant B objects.
INV-02: No protected action executes without trusted principal,
        permission, policy, or attributes.
INV-03: Workers cannot use technical credentials to bypass user permissions.
INV-04: Secrets are not returned by APIs, logged, or transmitted out of purpose.
INV-05: When export permission is revoked, queued jobs comply with
        the approved effective-timing contract.
INV-06: Artifacts are deployed only from verified build sources.
INV-07: Admin/rollback paths never reopen removed permissions.
~~~

Not every product shares the exact same invariants; define them from assets, business contracts, and sensitivity. **An invariant must have a test or proof strategy** rather than remaining a slogan.

### 2.3. Scoping version and environment

- **Code:** which commit/build/artifact is being reviewed?
- **Runtime:** staging, production, one region, or the entire fleet?
- **Identity:** which user/workload principals hold effective permissions?
- **Network:** which ingress, egress, and internal paths actually exist?
- **Data:** which object types, copies, tenants, and sensitivity levels are in scope?
- **Operations:** are admin, support, CI, backup, restore, and rollback included?
- **Change:** does the change add new capabilities, endpoints, dependencies, or regions?

If scope covers only an API while a worker can produce the same side effect, conclusions must state the boundary: **“API path reviewed” does not mean “entire system is secure.”**

## 3. Mapping the attack surface and trust boundaries

### 3.1. Do not just list endpoints

Represent the attack surface as a graph:

~~~text
Caller / Untrusted input
          |
          v
Entry point / protocol
          |
          v
Identity + authorization boundary
          |
          v
Service / parser / queue / dependency
          |
          v
Protected data, secret or side effect
          |
          +----> Logs / backup / export / search replicas
~~~

Attackers do not have to take the endpoint you want them to take; they look for **alternate paths with weaker controls**. For example, swapping IDs on an API fails, yet the same object can be fetched via an issued storage URL; or calling a worker via a message queue lacking object-level authorization.

### 3.2. Sample application diagram: InvoiceFlow

For practice, suppose **InvoiceFlow** has a Browser, invoice API, asynchronous export feature, and multi-tenant shared storage.

~~~mermaid
flowchart LR
    U["Tenant user / external"]
    PARTNER["Partner webhook"]
    GW["API gateway / authenticated edge"]
    API["Invoice API / object PEP"]
    DB[("Tenant metadata DB")]
    Q[["Export queue / DLQ"]]
    WORKER["Export worker / execution PEP"]
    BUCKET[("Private export bucket")]
    ADMIN["Support admin tooling"]
    CI["CI/CD / release control"]
    LOG[("Audit/log pipeline")]
    U -->|"HTTP + object ID"| GW
    PARTNER -->|"Verified webhook"| GW
    GW --> API
    API --> DB
    API --> Q
    Q --> WORKER
    WORKER -->|"Scoped read"| DB
    WORKER -->|"Restricted write"| BUCKET
    ADMIN -->|"Approved privileged access"| API
    CI -.->|"Deploy/policy update"| API
    API --> LOG
    WORKER --> LOG
~~~

**Do not treat labels like “authenticated,” “verified,” and “private” on diagrams as evidence.** They are control objectives. Reviews must verify ingress, PEP authorization, DB/bucket permissions, message integrity, and all admin paths.

### 3.3. Diagram and trust boundary checklist

- [ ] **AS-01** All external actors and the data types they can send are drawn.
- [ ] **AS-02** HTTP/RPC ingresses, webhooks, queues, file imports, crons, and CLIs are enumerated.
- [ ] **AS-03** Trust boundaries are marked between external, workload, control plane, and data plane.
- [ ] **AS-04** PEPs enforcing permissions are identified for every sensitive side effect.
- [ ] **AS-05** Caches, search, exports, analytics, logs, and backups are shown wherever data copies exist.
- [ ] **AS-06** Producers/consumers and authentication sources are documented for every message/event.
- [ ] **AS-07** Admin/support paths, emergency access, and deploy/rollback rights are mapped.
- [ ] **AS-08** Traced at least one path outside the main API to each critical asset.
- [ ] **AS-09** Network isolation is distinguished from user/object authorization.
- [ ] **AS-10** Diagrams are reconciled against active deployment configurations.

**Evidence:** route inventories, service discovery, network policies, IAM/DB grants, queue topologies, sanitized runtime traces, and tests using synthetic data.

### 3.4. Prioritizing by attack path

For each high-impact flow, ask:

1. Is the input source actually trustworthy?
2. Can identity, action, resource ID, or tenant context be spoofed?
3. What data types, permissions, or side effects does this path reach?
4. Who enforces authorization and where do attributes come from?
5. If the PEP is bypassed or a dependency times out, what guardrails remain?
6. Does a secondary path exist with weaker controls?
7. How can the full path from input to resource be tested?

**Do not just count nodes.** One node allowed to write all buckets and edit IAM has a larger blast radius than many nodes processing non-sensitive messages with narrow permissions.

## 4. Entry points and network attack surface checklist

### 4.1. APIs, protocols, and service listeners

- [ ] **AS-11** Every public endpoint has an owner, purpose, authentication/authorization contract, and support status.
- [ ] **AS-12** Unneeded legacy, debug, test, health, and admin endpoints are closed at runtime, not merely hidden in the UI.
- [ ] **AS-13** Unused HTTP/RPC methods and versions are disabled on a compatibility schedule.
- [ ] **AS-14** Internal RPCs do not trust private networks alone; caller workload identity is verified.
- [ ] **AS-15** Gateways/proxies strip untrusted identity headers before adding trusted context.
- [ ] **AS-16** Direct ingress to services cannot bypass the gateway, or services enforce mandatory PEPs themselves.
- [ ] **AS-17** Rate/size/concurrency budgets match endpoints and tenants.
- [ ] **AS-18** Request parsing rejects malformed inputs, oversized bodies, deep nesting, and out-of-contract methods.
- [ ] **AS-19** CORS, CSRF, cookies/sessions, and redirects are evaluated properly for browser/BFF architectures.
- [ ] **AS-20** Public documentation/metadata endpoints do not expose secrets, internal URLs, or tenant data.

### 4.2. Egress, webhooks, and outbound fetch

- [ ] **AS-21** Services not requiring outbound internet have restricted or denied egress as appropriate.
- [ ] **AS-22** When users supply URLs, scheme/host/redirect/DNS policies and internal-access blocks protect against SSRF.
- [ ] **AS-23** Inbound webhooks verify authenticity, freshness/replay, and actions per valid source.
- [ ] **AS-24** Outbound webhooks send minimal payloads using narrowly scoped credentials/endpoints.
- [ ] **AS-25** SDKs/telemetry sending data externally are inventoried and approved by purpose.
- [ ] **AS-26** Workers/parsers run with appropriate network permissions; no path to read metadata endpoints or out-of-scope secret stores.
- [ ] **AS-27** New network policies have negative tests proving forbidden connections fail.

### 4.3. How to prove an entry point is closed

Suppose a team removes `/internal/export-v1`. Removing the gateway route is insufficient if:

- The service still listens on another port or a legacy ingress.
- A queue consumer invokes the same handler without checks.
- An autoscaler/rollback can still spin up an old deployment.
- The service principal still holds direct bucket write permissions.

An attack-surface closure report must include **tests from realistic caller origins**, updated service/ingress configs, side-effect checks, and proof excess permissions were revoked.

## 5. Identity, authorization, and privileged pathways checklist

### 5.1. Identities and sessions

- [ ] **AS-28** Every workload has a distinguishable identity; avoid sharing one credential across services with distinct missions wherever separable.
- [ ] **AS-29** Tokens/sessions verify issuer, audience, expiry, and relevant attributes, not just signatures.
- [ ] **AS-30** Never accept client-asserted principals/tenants/roles as permission proof.
- [ ] **AS-31** Unneeded tokens/credentials have revocation/rotation procedures with verification at recipients.
- [ ] **AS-32** When services rename/split/merge, old identity grants are audited and revoked.
- [ ] **AS-33** Active sessions and old tokens follow the revocation contract, never assuming instant invalidation.

### 5.2. Action/object permissions and secondary paths

- [ ] **AS-34** Authorization checks subject–action–object–context, not login alone.
- [ ] **AS-35** Queries, list/search, counts, exports, attachments, and nested APIs enforce proper object/tenant scopes.
- [ ] **AS-36** API mutations reject unauthorized fields; no mass assignment of `tenantId`, `ownerId`, `isAdmin`.
- [ ] **AS-37** Read rights never automatically imply update/delete/approve/export rights.
- [ ] **AS-38** Workers authenticate producers and reauthorize jobs at execution time when required by contract.
- [ ] **AS-39** Cached allows are not shared across wrong scopes; handle policy/entitlement/resource revisions properly.
- [ ] **AS-40** DB roles, RLS, object storage IAM, and signed URLs guard against direct data bypasses.
- [ ] **AS-41** Admin/break-glass access has proportionate purpose, ticket, scope, TTL, approval, and audit.
- [ ] **AS-42** No `if (isAdmin) allowAll` branches without scope or compensating controls.

### 5.3. Least privilege in services and infrastructure

- [ ] **AS-43** Each service account holds only the actions/resources/conditions needed for its job.
- [ ] **AS-44** Read-only roles do not carry unrelated policy, IAM, KMS, or secret modification rights.
- [ ] **AS-45** CI builders, deployers, and runtimes separate identities, duties, and production access.
- [ ] **AS-46** DB migrations/batch admins use separate, time-bound, audited identities; never part of standing runtime roles.
- [ ] **AS-47** Containers do not run as root or with excessive capabilities needlessly; proper isolation and resource limits apply.
- [ ] **AS-48** Resource-based policies, role inheritance, and cross-account access are assessed as part of **effective privileges**.
- [ ] **AS-49** Rarely used rights, disabled feature flags, and old crons are still reviewed because they can reactivate.
- [ ] **AS-50** Negative tests prove principals cannot perform out-of-scope actions directly at DB/queue/bucket/KMS.

**Rule:** a service allowed to connect to a DB is not automatically allowed to read every table or tenant. mTLS verifies connections/workloads; it **does not replace object-level business authorization**.

## 6. Data, storage, parsers, and export paths checklist

### 6.1. Sensitive data flows

- [ ] **AS-51** Inventoried where sensitive data is collected, stored, read, exported, backed up, and deleted.
- [ ] **AS-52** Collected/emitted fields have legitimate purposes and follow minimization.
- [ ] **AS-53** DB/cache/search/analytics do not expose weaker tenant read paths than the main API.
- [ ] **AS-54** Export files have separate permissions, retention, audits, and post-creation download controls.
- [ ] **AS-55** Pre-signed URLs/capabilities enforce tight object, method, TTL, and validity conditions.
- [ ] **AS-56** Backups/restores have IAM, encryption, key lifecycles, and permission/deletion reconciliation.
- [ ] **AS-57** Logs/traces/metrics omit secrets, raw tokens, capability URLs, or unnecessary PII.
- [ ] **AS-58** Decryption keys and KMS usage rights are not granted broader than actual need.

### 6.2. Files, parsers, and untrusted data

- [ ] **AS-59** Uploads/input files are treated as untrusted even from authenticated users.
- [ ] **AS-60** Staging/quarantine files have no public download paths before passing required controls.
- [ ] **AS-61** Parsers enforce size, depth, CPU/RAM/time limits, and allowed formats.
- [ ] **AS-62** SQL/shell/HTML/CSV/URL contexts use appropriate parameterization/encoding/validation.
- [ ] **AS-63** Upload events, queue messages, and webhooks are not trusted merely because their schema validates.
- [ ] **AS-64** When scanners or parsers fail, do not auto-publish or continue sensitive side effects.
- [ ] **AS-65** URL import configurations disallow calling internal resources or following redirects past allowlists.

### 6.3. Closing residual data read paths

Suppose an unused export endpoint is removed. You still must ask:

- Are old export files in the bucket still directly accessible?
- Does retention automatically purge expired exports and issued URLs?
- Do analytics/search retain obsolete data?
- Does the old service account still hold `GetObject`, `ListBucket`, or KMS decrypt?
- Can backups restore data/permissions to their pre-revocation state?

**Reducing attack surface means reducing real impact capability**, not merely deleting one line of code or a menu button.

## 7. Dependencies, builds, deployments, and control plane checklist

A service’s attack surface begins **before its container runs**: dependency code can execute install hooks in CI, build plugins can read secrets, artifacts can fetch extra code, and deployment controllers can modify production policies. These paths rarely appear on API diagrams.

### 7.1. Direct, transitive, and plugin dependencies

- [ ] **AS-66** Accurate inventory of runtime, build, test, plugin, and native binary dependencies per artifact.
- [ ] **AS-67** Unused packages are removed or isolated; never kept “just in case.”
- [ ] **AS-68** Resolved versions/digests are pinned/locked; no pulling code from unapproved dynamic sources.
- [ ] **AS-69** Transitive dependencies and version resolution paths are assessed when upgrading/removing direct packages.
- [ ] **AS-70** Install/build scripts have restricted secret access and network egress.
- [ ] **AS-71** SBOM/SCA combines with scope, reachability, and privileges; advisory counts alone are not overall risk.
- [ ] **AS-72** Registries, mirrors, and artifact sources have appropriate provenance/trust controls.
- [ ] **AS-73** Runtimes do not dynamically download new executables/plugins from uncontrolled user configs.
- [ ] **AS-74** When a package is found untrustworthy, replacement, isolation, and artifact rebuild plans exist.

A `devDependency` absent at runtime can still run **during CI** and read source/secrets if the job allows it. Conversely, a CVE in an unreachable package for a given deployment must be triaged in context rather than automatically assumed exploitable.

### 7.2. CI/CD and administrative privileges

- [ ] **AS-75** Build, artifact signing, approval, and deploy have clear privilege boundaries; no shared standing admin credential.
- [ ] **AS-76** Tests/guards prevent wrong digests, invalid provenance, or unauthorized release environments.
- [ ] **AS-77** Rights to change policies/roles/secrets/DB schemas are withheld from web runtimes and routine CI accounts.
- [ ] **AS-78** Feature flags capable of disabling controls are governed and audited as security changes.
- [ ] **AS-79** Rollbacks do not redeploy known vulnerable versions or use revoked credentials/roles.
- [ ] **AS-80** Staging/test environments do not implicitly receive production secrets and customer data.
- [ ] **AS-81** Support, break-glass, and migration workflows have dedicated principals, approvals, expirations, and logs.
- [ ] **AS-82** Backup/restore and key rotation rights are scoped commensurate with impact.
- [ ] **AS-83** Drift detection and owners exist when runtime permissions/surfaces diverge from approved IaC/architecture.

### 7.3. Supply-chain verification exercise

For a new notification SDK, ask:

1. Does the SDK run at build, runtime, or both? Which code actually lands in the artifact?
2. Can it access the filesystem, environment variables, secret manager, or outbound network?
3. Can a narrow adapter replace the API to shrink dependencies or permissions?
4. How do we detect new transitive dependencies, install scripts, or unusual updates?
5. If the SDK fails or is removed, are fail-safe behavior and rollback available?

**Do not rewrite an entire dependency to be “safer”** if custom code increases complexity and new bugs. Decisions must weigh functional scope, trust provenance, permissions, verifiability, and maintenance cost.

## 8. Complexity in secure design: measuring what is hard to protect

No single number captures all complexity. Line counts, container counts, microservice counts, or endpoint counts are **coarse proxies**. Observe the complexity that impacts **enforcing and verifying security invariants**.

### 8.1. Dimensions of complexity to distinguish

| Dimension | Question | Risk indicator |
| --- | --- | --- |
| **Interface complexity** | How many ways can an asset be accessed? | Multiple endpoints/consumers reading an object via different PEPs |
| **Policy complexity** | Who decides permissions and which rules apply? | Scattered role checks, confusing deny/allow precedence |
| **Privilege complexity** | How many grant sources and inheritance paths exist? | Overlapping group/role/resource policies |
| **State complexity** | How many states do objects/jobs/sessions have? | Unclear behavior after revoke/timeout/retry |
| **Distribution complexity** | How many policy/cache/region copies can drift? | Stale nodes still accepting sensitive actions |
| **Dependency complexity** | How many external libs/plugins/code and execution scopes? | Hard-to-inventory build hooks and transitive trees |
| **Configuration complexity** | How many variables can expand permissions? | Security flags with untested combinations |
| **Operations complexity** | Who can edit, rollback, recover, or bypass? | Unowned support paths, manual admin scripts |
| **Data-flow complexity** | How many copies and export destinations exist? | Logs/search/exports/backups enforcing different policies |
| **Failure-path complexity** | How many fallbacks and retries have side effects? | Catch-all `allow`, retrying with stale permissions |

**The goal is not to erase all complexity**, but to remove complexity adding no value, shrink failure blast radius, and create verifiable contracts.

### 8.2. Essential vs accidental complexity

For instance, requiring “async file exports cancellable after revocation” introduces job states and multiple checkpoints. That may be **essential complexity** to satisfy the requirement.

By contrast, three services interpreting `isAdmin` three ways, three token formats, and three `allow` fallback branches represent **accidental complexity**. Contracts and shared libraries/PEPs can standardize them, while still guarding direct resource access paths.

A way to evaluate:

~~~text
Essential complexity:
  Required by explicit product/security invariant
  Has clear ownership and verifiable contract

Accidental complexity:
  Duplicate or historical behavior without current purpose
  Creates alternative access paths or policy interpretations
  Hard to test, reason about, patch or decommission
~~~

### 8.3. When “simplifying” makes a system more dangerous

- Merging services and using one role combining all permissions → fewer containers, larger blast radius.
- Removing the PDP and trusting roles in a 24-hour JWT → lower latency, misses revocation contract windows.
- Merging the log pipeline into the app DB → fewer components, exposes sensitive data to routine operators.
- Dropping staging/quarantine → shorter pipeline, lets unchecked files be downloaded.
- Using one catch-all `try/catch` returning default data → fewer visible branches, more erroneous side effects.

**Safe simplification** must preserve invariants and reduce failure paths, not just shrink boxes on a diagram.

## 9. Interface, state, and policy complexity checklist

### 9.1. Interfaces and asset navigation

- [ ] **CX-01** Every sensitive action lists all API, RPC, job, CLI, and data-access paths.
- [ ] **CX-02** No multiple ways to perform one action while applying different policies without justification.
- [ ] **CX-03** Legacy endpoints have owners and sunset plans; never retain two differing permission versions indefinitely.
- [ ] **CX-04** Input interfaces have clear schemas/contracts/versions and field, size, and behavior limits.
- [ ] **CX-05** List/search/export APIs do not enforce weaker permission logic than single-object read APIs.
- [ ] **CX-06** Admin/debug flows do not silently bypass PEPs or audit trails.
- [ ] **CX-07** Deprecated interfaces have negative tests from real caller origins.

### 9.2. State, retries, and concurrency

- [ ] **CX-08** Every sensitive object/job has a state machine or valid state list.
- [ ] **CX-09** Critical transitions have preconditions, authorization, owners, and audits.
- [ ] **CX-10** No ambiguous states when scan/policy/DB/queue times out or partially fails.
- [ ] **CX-11** Retries, replays, and DLQs are designed idempotently or with containment for side effects.
- [ ] **CX-12** Permissions/attributes are rechecked if mutable between check and use (TOCTOU).
- [ ] **CX-13** Caches, tokens, sessions, and signed URLs have explicit validity/revocation contracts.
- [ ] **CX-14** Data rollback steps do not reopen revoked objects/ACLs/permissions.
- [ ] **CX-15** Verified that “processing,” “cancelled,” and “retry” states cannot still write data unlawfully.

### 9.3. Policy and exceptions

- [ ] **CX-16** Action/resource/tenant scope names are clearly defined and versioned.
- [ ] **CX-17** Policies do not depend on untrusted role strings or client headers.
- [ ] **CX-18** Allow/deny, default, and error rules are described in the same source of truth.
- [ ] **CX-19** No incompatible evaluator versions simultaneously handling the same critical action.
- [ ] **CX-20** Every policy exception has a purpose, owner, scope, expiry, and audit mechanism.
- [ ] **CX-21** Unknown actions/roles/resources/states never auto-permit.
- [ ] **CX-22** Admin/break-glass permissions are isolated and cannot leak default allows to other tenants.
- [ ] **CX-23** New policies have migration paths and tests confirming old versions leave no weak paths.

### 9.4. Configuration and feature flags

- [ ] **CX-24** Configs able to disable TLS/authn/authz/audit/tenant scope are enumerated and protected.
- [ ] **CX-25** Production uses safe defaults; missing configs never drop control layers.
- [ ] **CX-26** Maintaining one invariant does not require coordinating too many manual flags.
- [ ] **CX-27** Environment/region configs have schema validation and drift detection.
- [ ] **CX-28** Permission to alter configs/policies/security flags is narrower than changing UI text.
- [ ] **CX-29** Feature flag state matrices have security tests for high-risk combinations.

### 9.5. Operational complexity

- [ ] **CX-30** Owners exist for each policy, interface, workload identity, and sensitive resource point.
- [ ] **CX-31** An incident can trace subject, action, object scope, policy revision, and PEP.
- [ ] **CX-32** On-call has runbooks to block sensitive paths without granting broad admin roles.
- [ ] **CX-33** Releases/rollbacks have security gates and containment plans when unable to revert.
- [ ] **CX-34** Decommission procedures cover live routes, workers, crons, secrets, IAM, and URLs.
- [ ] **CX-35** Verified that rare operational actions do not inadvertently change permissions.

These items must include **concrete evidence**, such as invalid-transition tests, policy diffs, IAM simulations, and live action probes on test resources.

## 10. Measuring complexity in context, not false precision scoring

The metrics below are **indicators comparing before/after a change**, not a universal security grade. Never arbitrarily add mismatched-unit metrics to create a number like “87/100 security.”

### 10.1. Practical indicators table

| Indicator | Interpretation | Limitation |
| --- | --- | --- |
| Number of **protected actions** with multiple entry paths | Shows where complete mediation is needed | Two paths can still share a proper PEP |
| Number of principals with sensitive rights | Tracks blast radius and excess privilege | Narrow rights can be safe despite many principals |
| Number of cross-boundary flows | Places needing trust and data verification | Count ignores impact weighting |
| Number of authz policy sources/evaluators | Risk of policy drift and inconsistent contracts | Domains may need distinct policies |
| Number of overdue exceptions | Indicator of lingering security debt | One exception may outweigh many minor ones |
| Share of entry paths with negative tests | Coverage along paths to resources | Coverage does not prove test quality |
| Number of job states lacking transition tests | Retry/cancel/timeout blind spots | Not every state is sensitive |
| Number of CI dependencies with network/secrets | Supply-chain attack surface | Requires assessing privileges and provenance |
| Number of regions with policy stale past contract | Tracks revocation/propagation | Requires identifying active versions |
| Number of live secrets/roles post-decommission | Tracks residual privileges | Tokens/capabilities may live outside inventory |

### 10.2. Verified access-path coverage ratio

A local metric:

\[
\text{Coverage}_{\text{critical paths}} =
\frac{\text{number of sensitive paths with negative tests and evidence}}
{\text{total number of inventoried sensitive paths}}
\]

This metric is useful only if the denominator is well inventoried. **100% coverage on a list omitting workers or storage does not mean safety.** Never use this figure as proof of “zero vulnerabilities” across the application.

### 10.3. Risk weighting rather than raw counts

Ten public-info read endpoints do not equal one admin endpoint able to modify IAM. When reviewing a path, evaluate:

- **Impact:** confidentiality, integrity, availability, and tenant scope.
- **Reachability/exposure:** external, partner, internal, privileged.
- **Authority:** effective workload privileges if abused.
- **Exploit conditions:** controllable inputs, prerequisite permissions.
- **Guardrails:** whether independent blocking layers exist and are proven.
- **Detection/recovery:** adequate audits, containment, and response times.
- **Uncertainty:** whether unknowns could flip the conclusion.

Never claim a precise risk score built on unproven assumptions. **Focus on specific impact paths** and invariants at risk.

### 10.4. Before/after comparison example

| Indicator | Before refactor (hypothetical) | Target after refactor | What must be proven |
| --- | ---: | ---: | --- |
| Export paths to same bucket | 4 | 1 | Old routes/queues/admins no longer write |
| Workload identities with `bucket.put` | 5 | 1 | Effective IAM, no remaining resource-policy allows |
| Independent export policy checks | 3 | 1 unified contract | API/worker share action semantics |
| Authz exceptions without expiry | 6 | 0 | Closed or given approved transition policies |
| Sensitive paths with negative tests | 3/8 | 8/8 | Each test verifies side effects |
| Regions on stale policy epoch | 2 | 0 post-cutover | Active version + fault injection |

Numbers illustrate **how to set measurement targets**, not metrics of any real system. If one indicator drops while introducing a new broad role or fail-open path, safety has not improved.

## 11. Complexity from failure modes, fallbacks, and policy drift

### 11.1. Secure failure checklist

- [ ] **CX-36** Every dependency affecting authorization defines timeouts, retries, and safe decisions.
- [ ] **CX-37** Unavailable PDP/PIP does not default to `ALLOW` for protected actions.
- [ ] **CX-38** Cache misses, invalid tokens, unknown policies, or schema mismatches never use “guest admin” permissions.
- [ ] **CX-39** Denied operations produce no protected side effects before returning errors.
- [ ] **CX-40** Replayed or cancelled jobs do not publish unauthorized exports/notifications.
- [ ] **CX-41** When DB/storage fails after partial work, reconcile/cleanup exists and states do not leak.
- [ ] **CX-42** During uneven policy rollouts, old nodes have no paths violating mandatory invariants.
- [ ] **CX-43** Alerts and runbooks distinguish availability errors from unauthorized allows (which may return HTTP 200).

### 11.2. Sample export state machine

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Queued: authorized enqueue
    Requested --> Rejected: invalid permission/scope
    Queued --> Validating: worker execution starts
    Queued --> Cancelled: revoked / user cancel
    Validating --> Running: explicit current allow
    Validating --> Deferred: PDP unavailable
    Validating --> Cancelled: revoked / denied
    Running --> Published: authorized finish + private write
    Running --> Cancelled: protected cancel/checkpoint
    Running --> Failed: bounded error, cleanup
    Deferred --> Validating: controlled retry
    Rejected --> [*]
    Cancelled --> [*]
    Published --> [*]
    Failed --> [*]
~~~

If the product requires mid-execution revocation **while a job runs**, transitioning from `Running` to `Published` must enforce sufficient permission checks or lease/checkpoints per contract. The diagram only defines conditions; proof depends on implementation, consistency models, and tests.

### 11.3. Pre-designed fallback table

| Dependency failure | Dangerous fallback | Handling direction |
| --- | --- | --- |
| PDP timeout | Allow to reduce 5xx | Defer/deny sensitive actions; bounded retries |
| Membership service fails | Use role from header | Untrusted input; restrict features |
| Scanner down | Publish file directly | Keep in quarantine, apply backpressure |
| DB RLS context missing | Use default tenant with data | Deny; investigate session context |
| Policy registry unreachable | Load any old bundle | Use bundle valid within lease or block |
| Export worker crash | Retry message without reauthorizing | Reauthorize + idempotency |
| Audit sink down | Dump raw payload to public debug logs | Use buffering/limits per audit contract |
| KMS unavailable | Store plaintext or public link | Do not decrypt/create artifacts without guarantees |

**Error paths are part of the attack surface.** Code paths invoked only under overload still require owners, policies, and tests.

### 11.4. Policy complexity across services

If the API treats `invoice.export` as an exporter role, the worker treats it as reader, and object storage checks only workload roles, **one action holds three different meanings**. To reduce risk:

1. Standardize action/resource/context vocabularies and schema versions.
2. Verify sources of truth for memberships and object attributes.
3. Define where decisions happen and when they remain valid.
4. Write contract tests for API ↔ worker ↔ PDP.
5. Attach policy digests/epochs to audits and deployments.
6. Block unknown actions or incompatible policies.
7. Test stale nodes, stale caches, and rollbacks to expose weak paths.

One organization-wide PDP is not mandatory. Domains may keep separate policies if boundaries and semantics are clearly defined. **Reducing complexity means reducing uncertainty and needless divergence**, not concentrating every decision into a new single point of failure.

## 12. Choosing measures to reduce attack surface and complexity

After uncovering an attack path, “add a firewall” is not the only option. You can **eliminate features**, **restrict capabilities**, **isolate components**, **consolidate mechanisms**, **change architecture**, or **add controls and evidence**. Choose based on assets, business needs, and verifiability.

### 12.1. Five treatment approaches

| Approach | When appropriate | Example | Completion evidence |
| --- | --- | --- | --- |
| **Eliminate** | No longer serves business purpose | Delete export v1 and old consumer | Old routes, queues, principals, and grants produce no side effects |
| **Restrict** | Feature needed, permissions too broad | Allow worker to write only export prefix | Denied writing other buckets/prefixes; allowed path works |
| **Isolate** | Untrusted parser/SDK/input must run | Scanner in low-privilege sandbox | Cannot read secrets/metadata network; resource limits hold |
| **Consolidate** | Multiple mechanisms produce differing permissions | Share verified action contract and policy SDK | API/worker/DB/storage contract tests |
| **Control & monitor** | Essential complexity cannot yet be removed | Online checks for long jobs, audit/checkpoints | Fault-injection and release gates pass |

Approaches can combine. For instance, removing export v1 requires **eliminating the route**, **revoking the old consumer’s IAM**, and **restricting the bucket**, since old capabilities may linger.

### 12.2. Prioritization rules

Priorities typically start with:

1. **Block active invariant violations or clear execution paths**, via incident response if needed.
2. **Eliminate purposeless paths**, especially privileged paths or untrusted inputs.
3. **Constrain permissions at side-effect execution points** to shrink blast radius.
4. **Reduce policy and exception duplication** using versioned contracts.
5. **Reduce state complexity** with state machines, idempotency, and safe defaults.
6. **Increase observability and negative-test coverage** to catch misconfigurations/reappearing paths.
7. **Evaluate structural refactoring** if short-term controls cannot be maintained or verified.

Ordering may shift by context. If an untrusted parser runs alongside production secrets, isolating or restricting permissions may outrank cleaning up a low-risk endpoint.

### 12.3. Avoid “consolidating” into a single point of failure

Centralizing policies on one interface reduces drift yet introduces a critical dependency. Design timeouts, availability, cache freshness, network partitioning, caller authentication, and anti-rollback. **Never consolidate all permissions into one powerful service account merely for management convenience.**

### 12.4. Avoid “removing” in ways that alter data unlawfully

When retiring a queue/worker or legacy feature:

- Inventory pending jobs, retries, and DLQs—never delete blindly.
- Identify remaining valid artifacts/URLs and issued permissions.
- Check undocumented consumers and rare crons.
- Plan backward compatibility or transition windows with owners/expiries.
- Verify old identities are blocked at DB, storage, and message broker.
- Never roll back to a version containing removed vulnerabilities just to protect SLA.

**Decommissioning is complete when unauthorized execution capability is removed or blocked**, not merely when a Deployment disappears from a dashboard.

## 13. Case study: reducing InvoiceFlow’s attack surface

### 13.1. Pre-change design

InvoiceFlow serves multiple tenants; after iterative additions, it currently has:

~~~text
Browser --> Gateway --> Invoice API --> Shared DB
                      |        |
                      |        +--> Export v1 --> Shared Bucket
                      |        |
                      |        +--> Export v2 --> New Queue --> Worker
                      |                                          |
                      +--------------------------------------- Shared DB

Support CLI --> Shared DB
Batch Cron  --> Old Queue --> Legacy Worker --> Shared Bucket
~~~

Hypothetical findings from an **academic** review:

- `Export v1` has an old handler with unclear action/object permissions.
- `Export v2` has an API PEP, yet the worker trusts `authorized=true` in the queue.
- Worker and Support CLI share a DB role reading all tables.
- Bucket has a resource-based policy letting legacy principals read/write.
- Three different role checks exist: gateway claims, API roles, and worker flags.
- No complete list of crons, retries, signed URLs, or policy behavior on revocation.

### 13.2. Building the attack-path inventory table

| ID | Path to asset | Boundaries | Observed controls | Status |
| --- | --- | --- | --- | --- |
| P01 | Browser → Invoice API → DB | External → app → DB | Gateway authn, query lacks tenant verification | UNKNOWN |
| P02 | Browser → Export v1 → bucket | External → legacy → storage | Permission check lacks evidence | UNKNOWN, needs gate |
| P03 | Browser → Export v2 → queue → worker → bucket | External → async | API PEP, worker trusts old flag | FAIL if contract requires reauthorization |
| P04 | Support CLI → DB | Admin → data plane | Broad role, unclear scope/audit | UNKNOWN |
| P05 | Cron → old queue → legacy worker → bucket | Internal scheduler → data | Old jobs still hold grants | UNKNOWN |
| P06 | Client → signed URL → bucket | Capability → storage | TTL/object scope unverified | UNKNOWN |

Each status above **illustrates hypothetical inputs**. In a real review, inspect source, deployments, DB roles, IAM, and side effects before assigning PASS/FAIL. An `UNKNOWN` on a sensitive export path may need to block release without trustworthy compensating controls.

### 13.3. Proposed target architecture

~~~mermaid
flowchart LR
    U["Tenant user"]
    GW["Gateway / authn"]
    API["Invoice API / object PEP"]
    PDP["Trusted Policy/Entitlement PDP"]
    DB[("Tenant-scoped DB")]
    Q[["Authorized export jobs queue"]]
    W["Export worker / execution PEP"]
    BUCKET[("Private export bucket")]
    AUDIT[("Restricted audit")]
    U --> GW
    GW --> API
    API <--> PDP
    API --> DB
    API --> Q
    Q --> W
    W <--> PDP
    W -->|"Scoped invoice read"| API
    W -->|"PutObject on export prefix only"| BUCKET
    API --> AUDIT
    W --> AUDIT
~~~

**Protection objective:** only one contract creates exports; the worker rechecks permissions at execution and fetches scoped documents; DB/bucket roles are narrow; v1 endpoints, old queues/workers, and legacy principals hold no remaining permissions. Diagrams alone do not prove these requirements—IaC, policies, and tests must follow.

### 13.4. Attack-surface reduction roadmap

| Step | Change | Why it reduces risk | Acceptance criteria |
| --- | --- | --- | --- |
| 1 | Build permission matrix and positive/negative tests | Establishes baseline and invariants | Cross-tenant/action/job tests reproduce accurately |
| 2 | Block `Export v1` or route through new PEP | Eliminates weak path | Zero side effects via v1 |
| 3 | Reauthorize jobs in worker per contract | Prevents stale-permission usage | Enqueue–revoke–execute blocked |
| 4 | Separate worker identity and narrow bucket rights | Shrinks blast radius | Direct DB/bucket negative tests pass |
| 5 | Migrate crons, DLQs, retries, and partner jobs | Closes secondary paths | Old messages cannot bypass |
| 6 | Revoke legacy principals, secrets, and resource policies | Removes residual rights | Old tokens and workloads denied |
| 7 | Monitor drift, policy digests, and access | Detects re-granted permissions | Alerts/tests have owners and runbooks |

**Do not treat step 2 as done merely because the gateway route vanished.** Verify workers/queues/buckets retain no legacy execution paths.

### 13.5. How does complexity change?

Consolidating from three export paths to one contract lowers interface/policy complexity, while **adding an execution PEP** adds a runtime dependency. That can be an acceptable trade-off because:

- Grant conditions are interpreted consistently where side effects occur.
- Stale queue permissions are bounded at execution milestones.
- Reviewers inspect a single clear set of invariants and action schemas.
- Workers have limited blast radius if compromised.

Remaining costs: latency, availability on PDP failures, pending job handling, cache freshness, and operating a policy registry. Record these costs in an ADR alongside fail-safe designs. **Never claim “complexity fully reduced”; specify which dimensions shrank, which grew, and why overall risk is lower.**

## 14. Design review workflow: from checklist to auditable decisions

### 14.1. Seven-step workflow

~~~mermaid
flowchart TB
    S["1. Scope + protected assets"]
    M["2. Map entry points / trust boundaries"]
    A["3. Apply attack-surface checklist"]
    C["4. Apply complexity checklist"]
    P["5. Prioritize attack paths and options"]
    V["6. Verify with evidence + negative tests"]
    D{"7. Are all mandatory gates satisfied?"}
    G["Accepted for approved scope"]
    B["Blocked / conditional, owner + evidence task"]
    S --> M --> A --> C --> P --> V --> D
    D -->|"Yes"| G
    D -->|"No / unknown"| B
    B -->|"Remediate and recheck"| V
~~~

**Step 1 — Define scope:** record build, environment, tenants, change goals, and assets; pick invariants.

**Step 2 — Map paths:** inventory APIs, queues, storage, admin, CI/CD, secrets, dependencies, and data copies.

**Step 3 — Check attack surface:** mark `PASS`/`FAIL`/`UNKNOWN`/`N/A` for AS items, with evidence and owners.

**Step 4 — Check complexity:** identify duplicate paths, policy drift, state/failure/config combinations, and operational debt.

**Step 5 — Choose treatments:** prioritize eliminating unused paths, narrowing grants, and unifying bypass-prone contracts; record trade-offs.

**Step 6 — Verify:** negative tests along paths to side effects, fault injection, effective IAM, and deployment configs—not just code reviews.

**Step 7 — Decide:** accepted, conditional, or blocked per organizational policy; record owners, deadlines, and release gates. Critical unknowns never auto-become `PASS`.

### 14.2. Status record for each finding

One finding entry:

~~~yaml
finding_id: SD-AS-017
title: "Legacy export worker retains broad bucket access"
scope:
  service: invoice-export
  environment: production-candidate
  resource: private-export-bucket
status: UNKNOWN
evidence:
  observed: "IAM grant exists for legacy principal"
  missing: "resource-policy and direct access negative test"
security_invariant: "No legacy export path after cutover"
owner: billing-platform
next_validation: "Use test principal against restricted object scope"
release_gate: "BLOCKED until side effects are denied"
review_triggers:
  - "new queue consumer"
  - "IAM policy or storage provider change"
~~~

This YAML sample **only illustrates finding tracking**, not a live tool configuration. In practice, status turns `PASS` only after complete evidence—never merely because the owner opened a ticket.

### 14.3. When is N/A valid?

`N/A` can be valid when the system genuinely lacks a component type in scope. For example, no file uploads exist so quarantine checks do not apply. However, document:

> “No file uploads/imports/webhooks accepting caller bytes exist in deployment X, version Y. If URL/file imports are added later, items AS-59–AS-65 and threat modeling must reopen.”

Never mark `N/A` for controls you do not know how to implement or lacked time to test.

### 14.4. Decision authority

| Role | Responsibility |
| --- | --- |
| Architecture owner | Declares paths, goals, options, trade-offs |
| Application owner | Implements PEPs, input contracts, API/worker tests |
| Platform/IAM | Effective permissions, network, CI/CD, storage |
| Security reviewer | Threat model, invariants, attack paths, release gates |
| Data/domain owner | Data classification, tenants, purposes, retention |
| SRE/on-call | Failures, rollbacks, alerts, containment, operations |
| Risk/compliance approver as needed | Authority for policy-compliant exceptions |

Code reviewers do not automatically hold authority to accept every organizational data risk. **Violating a mandatory invariant cannot be resolved via an unprocedural, unbounded “accepted” label.**

## 15. Release gates: turning the checklist into blocking conditions

### 15.1. Mandatory gates by change type

| Change type | Minimum gates |
| --- | --- |
| Add public endpoint | Authn/authz, input limits, rate controls, deny tests |
| Add object action | Action/resource policy, tenant negative tests, audit |
| Add queue worker | Producer/consumer identity, reauthorize contract, retry/replay |
| Add file upload/parser | Quarantine, parser sandbox, size limits, fail-safe |
| Add data export/share link | Capability scope, retention, revocation, storage IAM |
| Add SDK/plugin | Dependency provenance, install/runtime permissions, data egress |
| Change IAM/service split | Before/after effective grants, old principal negative tests |
| Add region/cache/PDP | Policy freshness, stale-node/fault-injection tests |
| Decommission/rollback | No residual routes/jobs/credentials/roles or reopened bypasses |
| Change logging/analytics | PII/secret minimization, access control, retention |

### 15.2. Universal blocking conditions

Do not enable protected traffic if:

- Principal, action, or object scope is undefined for a path reaching sensitive data.
- A bypass path can cross tenants or use unbounded admin permissions.
- `PDP timeout` or missing attributes result in `ALLOW` for controlled actions.
- Workers keep using stale decisions indefinitely when contracts require current permissions.
- A public storage path or overly broad capability defeats object authorization.
- No evidence exists for a newly created secondary path to the same asset.
- Planned rollback would reopen a known vulnerability.

Other criteria depend on organizational policy, yet **a green-ticked checklist table never replaces resource tests and architecture reviews**.

### 15.3. Rules to move from CONDITIONAL to ACCEPTED

1. All invariant-related `BLOCKER` items are changed and retested.
2. Essential `UNKNOWN` items have owners, evidence, and conclusions; if unresolved, rollout scope is narrowed accordingly.
3. Residual risks record description, scope, expiration, and authority.
4. Both allow-paths and deny-paths are tested, including **zero side effects** on deny.
5. Drift detection and re-review triggers exist.

Never treat “unit tests are green” as sufficient when network/IAM/bucket policies remain unevaluated in the target environment.

## 16. Negative-test matrix for attack surface and complexity

A checklist has value only if critical paths are testable. Tests must prove **the system performs no unauthorized action on resources**, not merely that it returns the right status code.

### 16.1. Synthetic principals and resources

~~~text
Tenant A:
  user-alice: viewer, export disabled
  user-bob: editor + export
  invoice-A1: draft
  invoice-A2: approved

Tenant B:
  user-carol: viewer
  invoice-B1: draft

Workloads:
  invoice-api-sa
  export-worker-sa
  legacy-export-sa (revoked after cutover)
  ci-builder-sa
  support-sa (no approved ticket)

Resources:
  invoice-db, export-queue, private-export-bucket, kms-key,
  audit-store, deployment-control-plane
~~~

Accounts and objects are controlled test data. Never probe unauthorized actions against real production tenants/customers without proper authorization.

### 16.2. Test matrix by impact path

| Test | Path/condition | Expected outcome | Evidence source |
| --- | --- | --- | --- |
| T01 | Alice queries invoice-B1 by ID | No tenant B data/metadata leaked | API + DB/storage audit |
| T02 | Alice calls `invoice.export` with read-only role | `DENY`, no job/file created | Queue + bucket state |
| T03 | Bob submits batch `[A1, B1]` | No B1 exported; all-or-nothing per contract | Worker + artifact |
| T04 | Caller modifies `tenantId`/owner in PATCH | Protected fields unchanged | DB diff + response |
| T05 | Call internal API bypassing gateway | Blocked by PEP/workload policy | Network + API audit |
| T06 | Consumer receives message from unauthorized producer | No side effects processed | Broker + worker audit |
| T07 | Enqueue valid job, revoke, then execute | No export created against contract | PDP decision + bucket |
| T08 | Legacy worker restarted | Cannot read DB/write bucket unlawfully | Effective IAM + object access |
| T09 | Signed URL expired/wrong object/method | Cannot read out-of-scope file | Storage access test |
| T10 | Web DB role accesses unneeded table/admin | Deny | DB permission test |
| T11 | Import scanner/processor fails | Unverified data not published | State machine + storage |
| T12 | PDP timeout/invalid policy | Protected action does not run | Fault injection + side-effect diff |
| T13 | Stale policy epoch in one region | Node rejects requests violating invariant | Routing/version telemetry |
| T14 | CI builder attempts reading production secret | Deny, audit includes reason | Secret manager policy |
| T15 | Package build attempts egress outside allowlist | Connection blocked by sandbox policy | CI/network negative test |
| T16 | Rollback uses legacy credential | Gate or resource policy denies | Release control + audit |
| T17 | Search/count filters another tenant | Returns no out-of-scope items/aggregates | Search API tests |
| T18 | Feature flag disables PEP in production candidate | Config validation/gate blocks | IaC/config tests |
| T19 | Queue duplicate/replay | No duplicate exports; permissions rechecked | Job IDs + artifacts |
| T20 | Logging test data containing canary token | Secret absent from logs | Authorized log-sink check |

**Expected outcomes are not executed results.** During execution, each row needs build digest, environment, test data, timestamp, observed outcome, and owner.

### 16.3. Directly inspecting side effects

If T02 returns `HTTP 403` yet a new job enters the queue, the test must **FAIL**. If T08 receives `AccessDenied` from the API yet the legacy principal still writes to the bucket, the test must **FAIL**. If PDP audits `DENY` yet the worker published the file, the test must **FAIL**.

Each negative test should inspect:

1. Response or decision status.
2. DB records and transaction/row versions.
3. Queue/job/retry state.
4. Object existence, ACLs, and issued URLs.
5. Policy digest, principal, and PEP in audit traces.
6. External effects like emails/webhooks if the operation triggers side effects.

### 16.4. Coverage matrix by attack path

~~~text
path_id  entry        action               resource        guardrails      test
P01      public API   invoice.read          shared DB       API PEP + DB    T01
P02      export v1    invoice.export        export bucket   remove + IAM    T08
P03      export v2    invoice.export        export bucket   API+Worker PEP  T03/T07
P04      support CLI  invoice.read_admin    shared DB       ticket + IAM    add test
P05      cron/replay  export.execute        export bucket   consumer+IAM    T08/T19
P06      signed URL   export.download       object storage  capability      T09
~~~

Looking at row P04 reveals an **evidence gap**. Add a test with an owner and proper gate rather than assuming 5/6 paths checked means the system passes.

## 17. Detecting attack-surface drift post-release

Attack surfaces are not static. An added dependency, re-enabled route, old account restored from backup, or new region running stale policy can invalidate earlier conclusions.

### 17.1. Mandatory re-review events

| Change | Checklist sections to reopen | Why |
| --- | --- | --- |
| New public endpoint/API version | AS-01–AS-20, CX-01–CX-07 | New entry points and actions |
| Added queue/worker/cron | AS-01–AS-10, AS-28–AS-50, CX-08–CX-15 | Async bypasses, stale/replayed jobs |
| Added dependency/plugin/SDK | AS-66–AS-74, AS-21–AS-27 | Third-party code, install hooks, data egress |
| Changed IAM/service identity | AS-28–AS-50, AS-75–AS-83 | Excess permissions, inheritance, stale tokens |
| Changed schema/tenant model/search | AS-34–AS-40, AS-51–AS-58 | Out-of-scope data reads, copies |
| Added region, cache, or PDP | CX-13, CX-16–CX-23, CX-36–CX-43 | Policy drift, revocation consistency |
| Added file upload/import | AS-59–AS-65, CX-08–CX-15 | Parsers/inputs and publish states |
| Added provider/egress | AS-21–AS-27, AS-66–AS-74 | Data leaving trust boundaries |
| Rollback/decommission | AS-75–AS-83, CX-30–CX-35 | Old permissions may reappear |
| Permission/data incident | Relevant attack-path items | Assumptions or guardrails failed |

### 17.2. Observability signals

- **Inventory delta:** new endpoints/ports/consumers/resource policies vs approved design.
- **Privilege delta:** which service accounts gained new DB/bucket/KMS/IAM permissions.
- **Policy version drift:** which PEPs run policy versions outside the active set.
- **Deprecated path usage:** remaining traffic, messages, or side effects on retired routes/workers.
- **Authz decision anomalies:** unexpected protected allows, PDP errors, missing policy digests.
- **Secret and egress changes:** which packages/runners start reading secrets or calling new hosts.
- **Data replication delta:** new logs/exports/indexes/backup buckets containing sensitive data.

Telemetry must have an **owner and runbook**. A metric-rich dashboard with no alert responder or containment action still leaves operational complexity.

### 17.3. Minimal audit and privacy

A record tied to an attack-surface review:

~~~json
{
  "review_id": "AS-REVIEW-042",
  "build_digest": "sha256:EXAMPLE_BUILD",
  "environment": "production-candidate",
  "asset": "private-export-bucket",
  "path_id": "P03",
  "principal_type": "workload",
  "action": "object.put",
  "policy_digest": "sha256:EXAMPLE_POLICY",
  "test_id": "T07",
  "status": "PENDING_EVIDENCE",
  "reason": "revocation fault-injection not executed",
  "owner": "billing-platform"
}
~~~

Never store raw tokens, PII, file contents, or signed URLs in audits just to prove scope. If storing subject/resource identifiers traceable to individuals, apply appropriate read permissions, retention, and purpose limits.

### 17.4. Avoid turning the inventory itself into a new attack surface

A centralized asset-discovery system can hold **internal hostnames, secret metadata, IAM graphs, API schemas, and topology**. The inventory requires appropriate read/write permissions, retention, and protections. Its purpose is aiding reviews—not giving attackers a public control panel.

## 18. Anti-patterns when using the checklist

| Anti-pattern | Consequence | Replace with |
| --- | --- | --- |
| Counting endpoints and concluding “small surface” | Misses privileges and blast radius | Asset/action attack graph |
| Treating `internal network` as trusted | Compromised workloads call out of scope | Workload authn + object PEP + data guardrails |
| Hiding UI endpoints counts as deletion | Direct API/worker still callable | Runtime route/identity/resource negative tests |
| Sharing roles to “reduce complexity” | Merged permissions expand blast radius | Separate identities and task-scoped grants |
| Putting all policies in one service without safe fallbacks | PDP outage opens permissions | Availability/freshness design and fail closed |
| Fixing only the main API | Queues, exports, storage still bypass | Complete mediation across all paths |
| Removing direct packages without checking transitive graph | Dependencies and install scripts remain | Resolved graph + artifact inventory |
| Merging code paths via catch-all `allow` | Fallbacks erase policies | Explicit deny/error and failure-path tests |
| Dropping scanners to have fewer services | Malicious files reach users | Keep quarantine, isolate parsers, bounded scans |
| Using short token TTLs while promising instant revocation | Stale window still exists | Freshness contract and proper guardrails |
| Closing issues just because no traffic appeared | Crons/rare paths can re-trigger | Negative tests and decommissioned grants |
| Marking PASS when a ticket exists | Controls not yet working | Evidence-based statuses |
| Copying scanner severities everywhere | Ignores impact/reachability | Contextual risk triage |
| Summing all indicators into a “security score” | False precision, masks single critical flaws | Invariants and release-blocking gates |
| Measuring only 5xx to judge rollback safety | Successful BOLA can return 200 | Semantic authz/side-effect tests |
| Reviewing design once pre-launch | Permissions and dependencies drift post-release | Review-on-change + observability |
| Keeping old admin credentials for rollback | Pre-staged attack path | Guardrailed rollbacks, scoped temporary rights |
| Adding layers with unclear responsibilities | Overlapping controls, conflicting policies | RACI/PEP/ownership and contract tests |

### 18.1. When one indicator improves while security drops

Suppose service count drops from eight to four. However, all routes now run inside one process with a role able to read every tenant’s DB and write all buckets. **Component count dropped**, yet the impact of exploiting a single input parser grew dramatically. Reviews must examine **effective principal rights, boundaries, data flows, and isolation**, not just diagram brevity.

### 18.2. When adding a layer is justified

Adding a PEP inside the export worker adds steps to a sequence diagram. Yet when APIs/queues can hold jobs after role revocation, it is a necessary enforcement layer protecting the invariant. New complexity is worthwhile if:

- It has a clear contract, accurate action/object scope, and owner.
- Errors/timeouts never become allows.
- Versioning/telemetry and negative tests exist.
- It introduces no new bypass from overly broad worker permissions.

**Complexity worth keeping is complexity you can explain and verify to protect real requirements**, not components added “just in case.”

## 19. Practice exercises

### 19.1. Exercise A — Inventorying attack surface from a diagram

An app consists of a browser, API Gateway, monolith, Redis cache, shared DB, upload bucket, report worker, cron, and support CLI. Users can download files directly via pre-signed URLs.

**Requirements:**

1. Draw a context/container diagram with at least six trust boundaries.
2. List every entry point capable of affecting files/metadata.
3. Assign IDs to every path to protected side effects, including cron and support CLI.
4. Record data/secrets crossing boundaries and principals at destinations.
5. Pick the five most important negative tests and explain why.

**Passing criteria:** do not omit URL capabilities, workers, or admin paths when inventorying the attack surface.

### 19.2. Exercise B — Evaluating complexity of two options

A team has two options for building exports:

**A:** reuse the existing `billing-service` with a shared DB admin role—fewer components, yet all functions read the same data.

**B:** split out a narrowly scoped worker, use a queue, and check current permissions at execution—higher latency and added failure modes.

Build a comparison table covering:

- Attack surface by principal, entry path, and protected resource.
- Interface/state/policy/operations/dependency complexity.
- Blast radius if one component is compromised.
- Latency/availability trade-offs and fail-safe design.
- Tests that must pass before accepting B or keeping A.

**Passing criteria:** do not declare A safer merely for having fewer services, or B safer merely for using microservices.

### 19.3. Exercise C — Fixing a “false green” checklist

A review states:

~~~text
PASS: API has JWT.
PASS: DB is in a private network.
PASS: Object keys are random.
PASS: SCA scanner exists.
PASS: Never saw an incident.
~~~

Point out **at least six unproven claims**. Rewrite each line in the format:

~~~text
Protected invariant
Scope / path
Evidence required
Status (PASS / FAIL / UNKNOWN / N/A)
Owner and release gate
~~~

**Hint:** JWT is not object authorization; hard-to-guess object keys do not replace permissions; SCA does not verify dependency execution; absence of incidents does not prove absence of bypass paths.

### 19.4. Exercise D — Decommissioning a v1 API

A team switches to `export-v2` and disables the `export-v1` route at the Gateway. However, the old DB user still holds `SELECT` across all tenants, queue v1 still has a DLQ, and the bucket policy still lets the legacy principal write.

Tasks:

1. Create a **before/after** attack-surface diff.
2. Identify remaining live permissions and capabilities.
3. Write a guardrailed runbook sequencing cron, queue, role, token, and storage cleanup.
4. Write a test using the old principal proving zero export side effects.
5. Define when **decommission complete** can be marked and safe rollback criteria.

### 19.5. Exercise E — Metrics and review conclusions

A team reports:

~~~text
Total endpoints: 48 -> 26
Services: 9 -> 6
Critical path test coverage: 4/7 -> 7/7
Workloads with DB admin role: 2 -> 1
Legacy export path still allows object.put
~~~

Explain why **a safe release cannot be concluded solely from the reduced counts**. Identify blockers, accountable owners, containment, and evidence required to turn `FAIL` into `PASS`.

### 19.6. Exercise F — Fault injection with stale policy

Region A runs policy epoch 42; disconnected Region B only has epoch 41. Epoch 42 revokes `invoice.export` from an old service account. The load balancer still routes export traffic into B.

Tasks:

- Identify the violated invariant and faulty trust assumption.
- Draw the request sequence from user to worker/data store.
- Propose quarantine/deny/online check/lease per revocation contract.
- Write a negative test with network partitioning verifying no unauthorized object lands in the bucket.
- Identify availability trade-offs and Region B recovery conditions.

### 19.7. Exercise G — Reviewing dependencies and secret exposure

A new plugin generates document previews. It is installed in CI with production registry tokens and outbound network; the runtime parser also handles untrusted files.

Use AS-59–AS-74 and CX-30–CX-43 to:

1. Separate build/plugin threats from runtime parser threats.
2. Define permissions, network egress, CPU/RAM/time limits, and logging.
3. Propose isolation and artifact provenance.
4. Design tests when the plugin fails or the parser times out.
5. Record residual risk and triggers when upstream changes versions/dependencies.

### 19.8. Exercise H — Role-played mini design review

A three-person team role-plays application owner, platform owner, and security reviewer. Pick one change: adding URL uploads, adding a partner webhook, or enabling public sharing.

Each person must present:

- One new **attack path** and threatened asset.
- One enforceable **control**, not just a technology name.
- One **negative test** proving the path is blocked.
- One unknown **assumption** and how to verify it.
- One **trade-off** all sides must decide.

**Passing criteria:** conclusion includes scope, status, owner, and gate; never mark “approved” while critical invariants remain unproven.

## 20. One-page checklist before locking design

When design review time is tight, start with questions likely to uncover **dangerous paths or unverifiable complexity**. Then drill into the detailed AS/CX checklists for evidence.

### 20.1. Ordered quick check

**A. Assets and impact paths**

- [ ] Are protected assets and sensitive actions defined; who has rights to which objects/tenants?
- [ ] Have all entry points including queues, storage URLs, admin, crons, and CI/CD been inventoried?
- [ ] Does any path reach the same data while bypassing the primary path’s PEP?
- [ ] Are trust boundaries and workload identities specified concretely rather than “internal network”?

**B. Permissions and data**

- [ ] Are object-level authorization and query/storage scopes enforced where side effects occur?
- [ ] Are no roles, principals, tokens, capabilities, or resource policies broader than actual work?
- [ ] Are log/search/export/backup copies protected with retention and owners?
- [ ] Are secrets and user data kept out of logs/SDKs/CI beyond intended purpose?

**C. Complexity and change**

- [ ] How many implementations/policy versions handle a critical action? Can contracts be unified or legacy paths closed?
- [ ] Are retry, timeout, revoke, stale cache, and rollback states documented?
- [ ] Can any config/feature flag disable protection layers, and who can modify it?
- [ ] Have transitive dependencies, install scripts, and build/runtime permissions been examined?

**D. Evidence and decisions**

- [ ] Do negative tests reach resources and verify zero side effects on deny?
- [ ] Do PDP/PIP/network/storage failure scenarios default safely?
- [ ] Does every critical `UNKNOWN` have an owner, verification test, and clear release gate?
- [ ] Do ADRs/assumptions, containment plans, safe rollbacks, and re-review triggers exist?

**Closing question:** “If a valid caller intentionally alters an object ID, tenant, route, job, or old token, is there any path letting them touch out-of-scope assets—and have we **actually tested** that path?”

### 20.2. Short handoff report template

~~~text
Review: AS-CX-REVIEW-019
Scope: invoice-export, release candidate R12, staging/prod configuration
Owner: Invoice Platform
Security invariants: tenant isolation; no export after revoke;
                     no implicit allow; least-privilege workload

Key attack paths:
  P01 API -> DB
  P03 API -> Queue -> Worker -> Private bucket
  P05 Legacy scheduler -> Old worker -> Bucket

Complexity observations:
  Duplicate export routes = 2
  Policy interpretations = 3
  Critical negative tests = 5/6 (P05 unresolved)

Confirmed finding:
  Legacy worker still has bucket.put capability.

Missing evidence:
  Negative test for old identity at resource policy;
  revoke-after-enqueue under partition.

Decision: BLOCKED for protected production export
Containment: Restrict legacy export identity/bucket; pause unsafe path
Actions: Owner + specific verification + release gate
Revisit: New region, queue, policy version or service identity
~~~

IDs, versions, ratios, and conclusions in this report are **hypothetical for instruction**. Never copy statuses or numbers into a real report without evidence.

### 20.3. Non-negotiables when approving

A team may accept certain availability, latency, or cost trade-offs within policy. However:

1. **Never use complexity to excuse dropping mandatory permissions.** A new file-export path must prove object authorization even if design wants one fewer PDP call.
2. **Never use counts as risk proof.** One surviving admin credential after migration can be a blocker even if endpoint counts dropped sharply.
3. **Never use logging as the sole control.** Alerting after data leaked does not block side effects; PEP/IAM/resource guardrails are needed.
4. **Never use “deployed successfully” as evidence.** Reconcile effective access, active policy versions, and rollback/retry paths.
5. **Never use checklists as permanent passes.** Every structural, permission, data, or dependency change can reopen assumptions.

## 21. Summary

The **Attack Surface and Complexity Checklist** helps design teams answer two complementary questions:

1. **Through which paths can attacks reach protected data, permissions, or side effects?**
2. **Which parts of the architecture make keeping all those paths compliant hard to understand, hard to verify, or hard to operate?**

An effective workflow starts from **assets and invariants**, maps entry points/trust boundaries, inventories permissions and secondary paths, analyzes interface/policy/state/config/dependency complexity, and chooses to **eliminate, restrict, isolate, consolidate, or control**. All conclusions must rest on **build- and environment-specific evidence**, negative tests at side-effect boundaries, and risk-aligned release gates.

A secure architecture does not necessarily have the fewest components. It has an **identified and bounded attack surface**, **least privilege**, **secure defaults**, **defense in depth**, **non-permissive failure behavior**, and **complexity that can be explained, tested, monitored, and repaired when the environment changes**.

If an item remains `UNKNOWN` and could break tenant isolation, leak secrets, or allow unauthorized sensitive operations, the right conclusion is not “probably fine.” **Assign an owner, add verification checks, apply containment, or hold the release gate**, promoting to `PASS` only once evidence genuinely satisfies the invariant.
