# Patch Testing: Verifying Patches Are Safe, Compatible, and Evidence-Backed

## 1. What Is Patch Testing?

**Patch testing** is the planned evaluation of whether **a patch actually remediates the targeted weakness or issue, functions properly in the target environment, and causes no unintended side effects**. Test evidence must enable accountable stakeholders to decide whether to deploy, expand rollout, hold, roll back, or add risk controls.

In **Patch management**, a patch may update:

- Application code, libraries, and transitive dependencies.
- Operating system, kernel, package manager, and system libraries.
- Container base images, runtimes, and Kubernetes components.
- Network appliances, firmware, hypervisors, or endpoints.
- Security configurations: IAM, authorization, firewalls, TLS, WAF, admission policies.
- Database engines, schemas, migrations, and database permissions.
- CI/CD plugins, build toolchains, artifact publishing, and supply-chain controls.
- Managed/cloud services, where the provider applies part of the updates.
- Temporary configurations used to reduce exposure before a permanent fix exists.

**Patch testing does not merely check whether the application starts successfully.** It must distinguish:

1. **Patch presence:** artifact/version/config changed as planned.
2. **Patch effectiveness:** the defect path or vulnerable condition is properly addressed.
3. **Regression safety:** critical functionality and security invariants remain intact.
4. **Operational readiness:** deployment, monitoring, rollback/recovery, and support meet requirements.
5. **Assurance evidence:** conclusions backed by test runs, builds, environments, versions, methods, and actual limitations.

In the **SECURITY_SECURITY_ASSURANCE** module, the guiding chain of reasoning is:

**Risk/threat → Security requirement → Vulnerability/finding → Patch design → Test objectives → Execution → Evidence → Deployment validation → Finding closure or residual-risk decision.**

> **An installed patch does not prove the vulnerability is remediated. A security scanner reporting no alerts also does not prove all exploit paths are eliminated.**

### 1.1. Concrete Example

Suppose Orders API lets user A mistakenly read tenant B's orders. Engineering patches the repository query to add a tenant filter.

Possible outcomes:

- Service unit tests PASS, yet the export API still reads across all tenants.
- The GET endpoint is fixed, yet Redis cache returns B's response without permission checks.
- Staging deployed the new build, while production still runs an old image digest.
- A DB migration fixes RLS, yet a worker uses a DB role with bypass privileges.
- The patch stops data leakage, yet blocks legitimate users.
- Canary reports no HTTP errors, yet latency spikes and queue backlogs exceed targets.

A strong patch test plan catches these possibilities **before confirming remediation succeeded**.

### 1.2. What Decisions Does Patch Testing Support?

| Decision | What Must Be Proven |
| --- | --- |
| **Merge code** | Fix logic meets requirements; unit/security tests and reviews pass |
| **Create release artifact** | Dependencies, toolchain, provenance, and security checks pass |
| **Deploy to staging** | Artifact boots, is compatible, and can be tested under representative configs |
| **Start canary** | Risks and rollback plans approved; monitoring ready |
| **Expand rollout** | Canary behavior and metrics satisfy acceptance criteria |
| **Close finding** | Fix/mitigation verified on required artifacts and scope |
| **Accept risk** | Substantiated rationale, proper authority, expiry, and compensating controls |

A "green build" report is merely one piece of evidence for one or more steps—never a substitute for the full decision.

## 2. Distinguishing Patch Testing from Related Activities

| Activity | Purpose | Insufficient to Conclude |
| --- | --- | --- |
| **Patch identification** | Identify vendor advisories and applicable fixes | Whether the patch is compatible |
| **Patch assessment** | Evaluate risk, applicability, priority, and strategy | No execution evidence yet |
| **Patch development** | Create code/config/artifact fixing the defect | Not yet proven flaw is gone |
| **Patch testing** | Verify fix and regressions in defined scope | Not yet certain production received it |
| **Patch deployment** | Deliver new artifact/config to environments | Does not prove control effectiveness |
| **Deployment verification** | Inspect runtime versions, digests, and behavior | May not cover every edge case |
| **Vulnerability scanning** | Detect vulnerability signals per rules/coverage | Cannot verify all business logic bugs |
| **Penetration testing** | Evaluate authorized exploit scenarios | Point-in-time; does not cover every path |
| **Risk acceptance** | Govern residual risk | Does not turn an existing flaw into fixed |

### 2.1. Patch Presence Differs from Patch Effectiveness

For example, a Linux distribution may **backport a security fix** into a package whose version string does not match the upstream version cited in the advisory. Concluding "unpatched" or "patched" from the version string alone can fail in either direction.

Combine:

- Vendor advisories and mappings to the exact running distribution/release.
- Package build metadata, changelogs, or trusted security notices.
- Version/digest of the actual artifact.
- Security behavior tests under authorized conditions.
- Remaining mitigations and assumptions.

Conversely, bumping a dependency version while app code still calls an insecure API **fails security objectives**.

### 2.2. Functional Smoke Tests Differ from Security Regression Tests

Smoke tests may check:

- Service starts and health endpoint responds.
- A valid user creates an order successfully.

Security regressions must check:

- User A cannot read order B.
- Unprivileged callers cannot issue refunds.
- Malformed inputs cannot cross validation boundaries.
- Revoked tokens are rejected per policy.
- Forged or replayed webhooks cause no side effects.
- Logs do not expose raw tokens or sensitive data.

Both are required, because a patch can **fix a flaw while breaking functionality**, or preserve functionality while **leaving a bypass**.

## 3. Security Objectives of Patch Testing

Typical security claims:

- **PATCH-OBJ-01:** the artifact/config slated for deployment is the exact approved build.
- **PATCH-OBJ-02:** the original vulnerability scenario no longer occurs within test scope.
- **PATCH-OBJ-03:** relevant bypass/variant paths are also tested.
- **PATCH-OBJ-04:** indirectly affected security controls remain operational.
- **PATCH-OBJ-05:** critical business functions, data, and integrations remain compatible.
- **PATCH-OBJ-06:** target availability, observability, and recoverability are preserved.
- **PATCH-OBJ-07:** rollout does not drop or invalidate evidence/auditing.
- **PATCH-OBJ-08:** rollback/roll-forward does not inadvertently reintroduce severe risk.
- **PATCH-OBJ-09:** test results link to finding, code, artifact, environment, and deployed version.
- **PATCH-OBJ-10:** when a test cannot run, **INSUFFICIENT_EVIDENCE/BLOCKED** is handled transparently.

### 3.1. Testable Security Requirements

**PATCH-REQ-01 — Fix verification**

> Before closing a vulnerability finding, the accountable team must provide evidence that the patch addresses the confirmed defect condition within the relevant asset/version scope, using a verification method suited to the security requirement.

**PATCH-REQ-02 — Security regression**

> Security invariants related to the change must have positive and negative tests, including alternate paths or fail-safe behaviors identified by the threat model where applicable.

**PATCH-REQ-03 — Artifact identity**

> Releases/deployments must use artifacts whose identity reconciles with approved builds and security test results; mismatches must trigger a blocker or authorized risk decision.

**PATCH-REQ-04 — Compatibility**

> Patches must not cause deviations beyond approved thresholds for essential functions, data contracts, and service objectives.

**PATCH-REQ-05 — Rollout verification**

> Before expanding canary percentages or completing deployment, teams must verify health, errors, latency, security events, and relevant business invariants over the defined observation window.

**PATCH-REQ-06 — Emergency exception**

> Trimming tests during emergency changes requires defined scope, proper authority, risk rationale, non-skippable checks, and a post-rollout evidence completion plan.

Specific thresholds, review cadences, deadlines, or SLAs must derive from the organization's **risk appetite, policies, and applicable obligations**, never arbitrary universal rules.

## 4. Patch Types and Testing Characteristics

| Patch Type | Common Pitfalls | Priority Testing |
| --- | --- | --- |
| **Application security fix** | Authorization, injection, SSRF, unsafe state transitions | Reproduction/regression per security invariant, API/business tests |
| **Direct/transitive dependency upgrade** | API/ABI breaking changes, CVEs, or malicious packages | SCA, artifact inventory, unit/integration, provenance |
| **OS/package update** | Service restarts, library ABIs, file permissions, reboots | Package verification, service health, OS configs, integration |
| **Kernel/hypervisor update** | Reboots, driver/virtualization shifts | Boot, workload health, runtime isolation, performance |
| **Container base image refresh** | Runtime binaries/users/certificates change | Image scans, signatures/digests, entrypoints, runtime tests |
| **Kubernetes component update** | API deprecations, admission/RBAC/network behavior | Cluster health, workload rollouts, policy tests |
| **Network/WAF/IAM patch** | Rule changes, overblocking/fail-open | Negative/positive access tests and effective configs |
| **Database engine/schema patch** | Migrations, locks, replication, compatibility | Schema/data integrity, downgrade/restore, load |
| **Cryptography/TLS update** | Handshakes, trust chains, certificate and key formats | Protocol/identity validation, compatibility, fallback rejection |
| **Secret rotation/credential response** | Consumers hold old tokens, service outages | Credential revocation, new credential success, old rejected |
| **CI/CD plugin/build tool patch** | Build behavior, runner permissions, artifact identity | Clean builds, locked graphs, provenance, negative source/integrity tests |
| **Managed service update** | Provider-executed changes | Vendor change evidence, consumer contracts, runtime checks |

**A single patch can span multiple layers simultaneously.** Upgrading Spring Boot runtime can alter the dependency graph, servlet behavior, TLS stack, and actuator configs; do not run SCA alone while skipping API authorization and deployment settings.

## 5. Scoping and Risk Tiering Before Testing

### 5.1. Intake Questions

1. **Why is the patch proposed?** CVE, pentest, incident, proactive hardening, or functional bug?
2. **What is the root weakness?** Exploit preconditions, attacker capability, and impact?
3. **What will the patch change?** Code paths, dependencies, IAM, DB schema, host OS, images, or policies?
4. **Which assets are affected?** Production/staging, tenants, regions, shared services, and clients?
5. **Service criticality and data classification?**
6. **Is there active exploitation evidence or suspected compromise?**
7. **Risk of delaying the patch?** Current exposure and compensating controls?
8. **Risk of deploying a faulty patch?** Outage, data loss, schema incompatibility, security regression?
9. **Which environments need testing?** What can be tested safely?
10. **Who decides release, exceptions, and rollback?**

### 5.2. Scaling Test Depth by Risk

| Scenario | Approach |
| --- | --- |
| Low-impact library change, no public exposure | Unit/integration + dependency verification + scoped tests |
| BOLA fix on public API holding PII | Authorization matrix, data-layer tests, alternate paths, audit, rollout gates |
| Kernel patch on production cluster | Canary nodes, compatibility/drivers, workload health, reboot/capacity plan |
| DB schema patch on large datasets | Migration rehearsal, backup/restore, dual-version compatibility, data checks |
| CI plugin patch with signing rights | Build-time isolation, source/provenance, artifact integrity, pipeline permissions |
| Emergency patch for active exploit | Immediate containment, minimal critical tests, progressive rollout, heightened monitoring |
| Managed platform auto-applied security update | Vendor evidence + consumer boundary tests + post-change monitoring |

Depth does not depend solely on diff size. **A one-line change in an authorization filter can carry higher risk than hundreds of UI lines.**

### 5.3. Distinguishing Vulnerability Risk from Change Risk

Patch management has **two risk dimensions**:

- **Vulnerability exposure risk if unpatched**.
- **Change/operational risk if the patch breaks systems**.

An emergency patch may carry high change risk yet still need rapid deployment if active exploitation risk is higher. Decisions must pair with containment, gates, and rollback/forward-fix plans—never just "too urgent to test".

## 6. Preflight: Establishing a Reliable Pre-Patch Baseline

### 6.1. Verify Inventory and Target Versions

Record:

- Affected assets, services, and owners.
- Package/product names, current versions, sources/advisories.
- CVE/CWE/finding IDs if any.
- Current artifact digests and deployment revisions.
- Target patched versions/builds/config revisions.
- Changelogs, compatibility notes, and required dependencies.
- OS/architecture, runtime versions, and migration prerequisites.
- Environments, tenants, and rollout sequence.
- Effective controls currently reducing exposure.
- Restore/backup readiness and rollback constraints.
- Security requirements and acceptance criteria.

Without establishing **current state**, proving the change reached the target state is difficult.

### 6.2. Read Advisories Discriminatingly

Vendor advisories usually state affected versions, fixed versions, preconditions, mitigations, and change notes. However, verify:

- The advisory **applies to your exact product/release/distribution**.
- Fixed versions and backported fixes if the vendor backports.
- Upstream packages vs. OS vendor-maintained packages.
- Whether restarts/reboots/migrations are required.
- Compatibility of configs and deprecated APIs.
- Package integrity/provenance and trusted sources.
- Advisory source, version, and review timestamp.

Never assume a patch is unapplied just because a version "looks old" when vendors backport; conversely, never trust solely that a package manager reported update success.

### 6.3. Functional and Performance Baselines

Before patching, capture appropriate baselines:

- Error rates, P95/P99 latency, throughput, and saturation.
- Business transaction success rates.
- Queue backlogs, retries, and dead-letter behavior.
- Database connections, locks, and replication lag.
- Memory/CPU, restart counts, and pod health.
- Audit event delivery, detection signals, and logging completeness.
- Artifact/image versions and effective configurations.
- Known existing functional defects and limitations.

Observing only post-patch without baselines or expected ranges makes separating new regressions from pre-existing bugs difficult.

### 6.4. Pre-Patch Snapshots and Recovery

Backups/snapshots aid recovery, yet verify:

- Do they cover the exact data and configs needing restoration?
- Were backups restore-tested per policy?
- Are privileges separated so the same credential cannot tamper with/delete them?
- Are retention, secret/revocation states, and tenant isolation constraints met?
- How will transactions occurring mid-rollout be reconciled?

**Having a snapshot does not guarantee safe rollback**, especially with database migrations or external side effects.

## 7. Designing a Patch Test Plan

### 7.1. Sample Patch Test Case

Each test case should record:

- Test ID and patch/change ID.
- Related security requirement, vulnerability/finding/threat ID.
- Asset, environment, version/build/digest, configuration.
- Preconditions, principal, permissions, and test fixtures.
- Action and trust boundary tested.
- Clear expected result.
- Actual result and evidence reference.
- Test runner/tool version, timestamp, reviewer.
- Severity on FAIL; status PASS/FAIL/BLOCKED/NOT_RUN.
- Limitations, excluded paths, and dependencies.

"Verify feature works normally" lacks an **oracle** clear enough for independent reviewer verification.

### 7.2. Layered Testing Matrix

| Layer | Purpose | Example Evidence |
| --- | --- | --- |
| **Static/diff review** | Identify changes and affected code paths | Code review, change sets, SAST |
| **Unit security tests** | Test logic and granular negative cases | JUnit results, assertions |
| **Integration tests** | Test real or realistic DB/IAM/cache/queues | Test runs, configs, fixtures |
| **API/contract tests** | Check callers and compatibility | OpenAPI/consumer test results |
| **End-to-end tests** | Verify cross-component business flows | E2E traces, state assertions |
| **Vulnerability verification** | Confirm defect condition is resolved | Controlled regressions, scans, vendor fix mappings |
| **Infrastructure/config tests** | Check policies and runtime boundaries | IaC/effective IAM/network evidence |
| **Performance/resilience tests** | Catch latency, resource, retry, and failure shifts | Baseline comparisons |
| **Deployment/canary tests** | Assess rollout in target environment | Deployment digests, metrics, alerts |
| **Recovery tests** | Validate backup/restore or forward-fix | Restore exercises, reconciliations |
| **Operating verification** | Confirm controls exist and operate post-rollout | Runtime audits, version inventories, retests |

Not every patch requires equal depth across all layers. Justify choices and document **untested risks**.

### 7.3. Positive, Negative, Boundary, Failure, and Bypass Tests

A security regression suite needs:

- **Positive:** authorized actions still succeed.
- **Negative:** unauthorized actions or dangerous inputs are blocked.
- **Boundary:** near-expiry tokens, file sizes, record counts, tenant boundaries.
- **Failure:** dependency timeouts, retries, partial commits, missing policies/identities.
- **Bypass:** secondary endpoints, bulk/export, workers, caches, search, direct service routes.
- **Concurrency:** concurrent writers, duplicate events, TOCTOU where relevant.
- **Rollback/upgrade skew:** older clients or workers interacting with new services.

Negative-only suites can PASS if an app rejects all requests. Conversely, positive tests miss most authorization flaws.

## 8. Testing Patch Effectiveness Against the Original Vulnerability

### 8.1. Start from Exploit Conditions, Not Just the CVE Name

A vulnerability record should specify:

- Root cause or flaw class.
- Input/actor/resource triggering failure.
- Preconditions and affected boundaries.
- Expected secure behavior.
- Pre-fix insecure behavior, if valid evidence exists.
- Patch change and new controls.
- Test oracle for the fix.
- Significant bypass variants.

For potentially harmful flaws, **reproducing dangerous exploits on production is not mandatory**. Use fixtures, sandboxes, mock services, or controlled labs within authorized scope.

### 8.2. Example: BOLA/IDOR

**Finding:** tenant A user reads tenant B's order by swapping the order ID.

**Requirement:** every order read must use verified principal and tenant context to check object authorization.

| Test ID | Principal | Resource | Expected |
| --- | --- | --- | --- |
| PATCH-AUTHZ-01 | A, tenant A | Order A | Allow, accurate data |
| PATCH-AUTHZ-02 | A, tenant A | Order B of tenant B | Deny/no disclosure |
| PATCH-AUTHZ-03 | Unauthenticated | Order A | Unauthorized |
| PATCH-AUTHZ-04 | A forging tenant B header | Order B | No privilege escalation |
| PATCH-AUTHZ-05 | A calls bulk export including B | Mixed orders | Discloses no B data |
| PATCH-AUTHZ-06 | A queries via search/cache | Order B | Receives no B data |
| PATCH-AUTHZ-07 | Worker receives forged context | Order B | Deny/quarantine |
| PATCH-AUTHZ-08 | A membership revoked | Order A | Deny per revocation policy |

Reading order A cleanly does not prove order B is blocked; both sides are required.

### 8.3. Example: Injection

If patching injection in a search endpoint:

- Review query construction and parameter binding.
- Test valid inputs and inputs with control characters/special structures in a lab.
- Verify query semantics did not shift unexpectedly.
- Confirm error handling leaks neither data nor stack traces.
- Check all other callers using the same query helper.
- Monitor query performance and indexes post-fix.

Never pick destructive payloads or test live exploits on production without authorization and blast-radius bounds.

### 8.4. Example: Authentication/Session

If a patch alters token validation:

- Valid tokens with right issuer/audience still succeed.
- Tokens with bad signatures, audiences, expiries, or malformation are rejected.
- No algorithm confusion or insecure fallbacks exist.
- Revoked tokens follow policy.
- Clock skew and key rotation are tested.
- Auth failure audits do not leak tokens.
- Downstream services do not trust self-asserted headers bypassing the gateway.

### 8.5. Example: Dependency CVE

When upgrading a dependency to patch a CVE:

1. Identify running artifacts/versions.
2. Verify patched version per exact vendor/package ecosystem.
3. Reconcile resolved direct/transitive graphs and lockfiles.
4. Assess whether vulnerable code paths remain reachable.
5. Check advisories/backports if version strings are non-intuitive.
6. Run SCA and tests suited to the vulnerability class.
7. Verify app behavior post-upgrade.
8. Match deployed image digest to tested image digest.

**Silenced scanners** may stem from rule database changes or lost coverage; **lingering alerts** may stem from version mapping/backports. Triage using evidence and methods.

### 8.6. Example: Misconfiguration/IAM

If a patch fixes IAM or network permissions:

- Authorized actors still execute valid actions.
- Unauthorized actors are denied under **effective runtime policies**.
- No secondary roles, inherited policies, or bypass paths remain.
- Audits log denials/successes per policy.
- When the policy service fails, the system does not fail-open.
- Recovery/admin procedures remain operational within scope.
- Deployment controller reconciliation does not revert permissions wide open.

## 9. Functional and Compatibility Regressions

### 9.1. Compatibility Domains

- **API contracts:** fields, status codes, backward compatibility, pagination.
- **Protocols:** HTTP/TLS, gRPC, messaging schemas, webhook formats.
- **Binary/API/ABI:** Java method signatures, native libraries, drivers.
- **Data:** schemas, serialization, field defaults, historical records.
- **Client versions:** older browsers/mobile apps/SDKs calling new services.
- **Databases:** migrations, drivers, pool behavior, transaction semantics.
- **Infrastructure:** container runtimes, host OS, kernels, CNI, admission.
- **Security configs:** default security headers, CORS, CSRF, session policies.
- **Observability:** logs, metrics, traces, correlation IDs.
- **Operations:** backups, restores, scheduled jobs, cron, monitoring agents.

A security library patch can break legitimate features if consumers rely on modified APIs or older defaults.

### 9.2. Contract Tests

For example, Orders API after an authorization patch:

- Valid order GET still returns the published schema.
- Error responses leak no sensitive data/details.
- Bulk exports preserve contract format and scope.
- Webhook contracts retain valid signatures/formats.
- Existing users with valid tokens are not logged out unexpectedly.
- Old clients cannot bypass security boundaries via fallbacks.

If a patch intentionally changes security behavior, API contracts and consumer comms may need updating; do not misclassify intentional security status code changes as regressions.

### 9.3. Business Invariant Regressions

For refunds:

- Total refunded amount never exceeds allowed limit.
- Permissions and approvals are checked every time.
- Duplicate retries never trigger double payouts.
- Failed transactions never leave inconsistent ledgers.
- Audits record actor, order, and outcome.
- Concurrent requests never violate invariants.

An "API returns 200" test fails to catch financial side effects occurring twice.

### 9.4. Dependency Graph and Supply-Chain Regressions

Post-patch:

- Were unreviewed new dependencies introduced?
- Does the lockfile diff match the patch plan?
- Are artifact provenance and checksums verified?
- Did build plugins or CI actions shift with the upgrade?
- Do packages add new install scripts or demand extra privileges?
- Were new CVEs or vulnerable transitive packages pulled in?
- Did licenses/contracts or runtime platform compatibility change?
- Does the SBOM reflect the final artifact?

A security patch must not inadvertently open another supply-chain risk vector unassessed.

## 10. Testing Data Migrations and Database Patches

### 10.1. Why Are Database Patches Hard to Roll Back?

DB changes can:

- Alter data types or constraints.
- Rebuild indexes and lock tables.
- Transform values or encryption formats.
- Modify access policies, triggers, or stored procedures.
- Add/alter RLS.
- Cause replication lag.
- Render old and new app builds incompatible.
- Trigger external side effects irreversible via image rollback.

Therefore, **code rollback does not equal data rollback**.

### 10.2. Expand–Migrate–Contract

A common pattern:

1. **Expand:** add schemas compatible with both old and new apps.
2. **Migrate/backfill:** move data in batches with audits/checkpoints.
3. **Validate:** check record counts, integrity, constraints, business invariants.
4. **Switch:** shift readers/writers per plan.
5. **Observe:** monitor errors, locks, latency, and replication.
6. **Contract:** drop old schemas once zero consumers remain, under approval.

Not every migration supports this pattern; choose based on database engine and change specifics.

### 10.3. Migration Test Matrix

| Test | Expected |
| --- | --- |
| Schema migration on representative dataset | Completes within approved limits |
| Load old data with new app | No data loss/misreads |
| Old app coexists during rollout | Compatible as planned |
| App rollback while schema expanded | No crashes or data corruption |
| Interrupted data backfill | Resumes/idempotent or restores per design |
| RLS/permissions post-migration | Tenant A cannot read tenant B |
| Constraints/unique indexes | No illegal duplicate state created |
| Encryption/key rotation transition | Valid data remains decryptable |
| Replication failover | No integrity loss or RPO violation |
| Restore exercise | Data and security controls recover per policy |

### 10.4. Data Integrity Assertions

Do not rely solely on row counts:

- Compare hashes/checksums using appropriate methods.
- Check nullability, referential integrity, and encoding.
- Compare totals across business dimensions.
- Verify tenant ownership and permissions.
- Reconcile transactions linked with external providers.
- Test historical/edge-case data.
- Store protected reconciliation results.

If near-production data is needed for simulation, enforce masking, approval, data minimization, and appropriate safeguards. Prefer synthetic fixtures.

## 11. Testing OS/Kernel, Firmware, and Infrastructure

### 11.1. OS/Package Patches

Checks may include:

- Installed package/version/build metadata matches vendor fix.
- Service startups and dependencies post-upgrade.
- Unexpected config file resets/merges.
- File ownership/permissions and systemd service users.
- TLS trust stores/certificates and crypto policies.
- Audit/EDR/monitoring agents operational.
- Scheduled jobs, log rotation, and backup clients.
- Disk space, reboot requirements, and boot behavior.
- Runtime application compatibility and host connectivity.

Never treat "package update command exited 0" as patch verified.

### 11.2. Kernels and Hypervisors

Kernel patches may require reboots or rolling node replacements.

Test:

- Actually running kernel version post-reboot, not just installed packages.
- Clean boot with intended kernel/configs.
- Driver/network/filesystem/virtualization compatibility.
- Container runtime, node agent, network policy enforcement.
- Security modules/hardening still enabled.
- CPU/memory/I/O/performance baselines.
- Pod eviction, rescheduling, and capacity headroom.
- Node recovery and rollback/rescue procedures.

Remember **installed kernel version ≠ running kernel version** until booted into the new build.

### 11.3. Network Appliances and Firmware

- Firmware identity and vendor patch applicability.
- Config backups/restore procedures.
- HA failover, routing, NAT, DNS, and firewall rules.
- Management plane access.
- Protocol/TLS compatibility.
- Throughput/latency and session persistence.
- Rollback/recovery per vendor limits.
- Audit logging and effective security policies.

Never run destructive or outage-inducing probes on production appliances outside approved scope.

### 11.4. Managed Services

For cloud-provider-executed patches, organizations may lack access to underlying host bytes. Still verify:

- Vendor change notices and maintenance scope.
- Effective service version/configuration.
- Consumer contract tests.
- Network/IAM/data security checks.
- Error, latency, failover, and recovery monitoring.
- Basis delineating provider vs. customer responsibilities.

Never demand unattainable provider evidence and automatically FAIL; instead document **shared responsibility, evidence limitations, and compensating checks**.

## 12. Container and Kubernetes Patch Testing

### 12.1. New Build Does Not Mean New Deployment

When patching container images, verify:

- Source commit and dependency lockfile.
- Base image digest and security fixes.
- Image scan/SBOM and provenance/signature policy.
- Built image digest.
- Deployment manifest actually references the right digest.
- Pods/runtimes actually run the right image identity.
- `SecurityContext`, service accounts, and `NetworkPolicy` have not drifted.
- Sidecars/agents and init containers updated where in scope.

Tags can be retargeted; **digests** bind builds, scans, and deployments.

### 12.2. Kubernetes Rollouts

Factors to examine:

- Readiness/liveness/startup probes and proper semantics.
- RollingUpdate `maxSurge`/`maxUnavailable` suited to capacity.
- PodDisruptionBudgets enforcing availability intent.
- Node scheduling/affinity/taints and resource quotas.
- Session affinity, long-running connections, and graceful termination.
- Migration/worker compatibility during mixed-version windows.
- DaemonSet/sidecar updates and version skew.
- RBAC/admission policies and network enforcement.
- Rollback behavior or GitOps reconciliation loops.
- Audits/metrics detecting failed rollouts.

**Pod Ready does not prove the security fix works.** Readiness reflects only what the probe checks.

### 12.3. Illustrative Manifest Example

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: orders-api
          # Use an actual approved image digest, not a placeholder when deploying.
          image: registry.example.org/orders-api:patched-release
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            initialDelaySeconds: 5
            periodSeconds: 5
~~~

This manifest is a **template** lacking full controls (secrets, `securityContext`, resource limits, policies...). A tag is used here for readability; environments requiring digest pinning must substitute a **verified digest** per policy. Never copy examples into production unreviewed.

### 12.4. Verifying Image Identity

An evidence-checking workflow can:

1. Obtain the digest from trusted build/promotion records.
2. Match the digest in the release approval.
3. Observe actual `imageID`/digests on pods.
4. Confirm all in-scope replicas/regions transitioned.
5. Confirm old vulnerable replicas no longer serve traffic unintentionally.
6. Check sidecars and scheduled jobs if relevant.
7. Run security regression tests through actual ingress/runtime.
8. Store coverage reports noting un-updated nodes/regions.

For partial rollouts, record **which pods/regions/tenants remain vulnerable** so completion is not reported prematurely.

## 13. Tiering Test Environments

### 13.1. Local/CI

Suited for:

- Unit tests.
- SAST/SCA/dependency checks.
- Static policy checks.
- Build and artifact verification.
- Test fixtures and local security invariants.

Limitation: mocks can mask integration flaws; auth providers/DBs/queues differ from runtime.

### 13.2. Integration

Suited for:

- Database schemas/RLS and connection pools.
- Redis cache scoping.
- API/authorization.
- Queues/workers/data exports.
- Webhook signatures/idempotency.
- Secret manager and IAM negative tests in sandboxes.

Requires synthetic test data and proper isolation.

### 13.3. Staging/Pre-Production

Suited for:

- End-to-end flows.
- Feature flags and routing.
- Production-like TLS/identity/network configs.
- Bounded load/resilience tests.
- Deployment, canary, and recovery rehearsals.
- Monitoring/alert pipelines.

**Staging parity must be evaluated**, never assumed identical to production. If staging uses a different IdP, DB role, or lacks a WAF, document those evidence limitations.

### 13.4. Production Verification

Execute only approved checks, avoiding destructive probes. May include:

- Version/image digest/config confirmation.
- Safe negative tests using synthetic identities/data.
- Health, audits, metrics, and traces.
- Canary business metrics/latency/errors.
- Effective IAM/network policies.
- Impact-assessed detection signal simulations.
- Rollout completeness.

Never use customer data or dangerous exploit payloads without authorization, controls, and impact assessments.

### 13.5. Representative Environments

Compare differences across:

| Component | Must Compare |
| --- | --- |
| Identity provider | Issuer, audience, MFA/session/revocation semantics |
| Authorization | Policy versions, tenant memberships, DB roles |
| Data stores | Engine/version, indexes, RLS, connection pools |
| Network | Gateways, WAF, ingress/egress, DNS, mTLS |
| Workloads | Replicas, CPU/memory, autoscaling, sidecars |
| Secrets | Distribution paths, scopes, rotation behavior |
| Traffic | Volumes, concurrency, edge cases |
| External integrations | Test doubles vs. provider contracts |
| CI/CD | Artifact identities and deployment pipelines |
| Monitoring | Metrics, alerts, audits, data masking |

A negative test passing in staging because of different firewall rules does not prove production authorization works.

## 14. Case Study: Patching a BOLA Flaw in Orders API

### 14.1. Hypothetical Architecture

A multi-tenant SaaS platform includes:

- Browser/mobile clients.
- API gateway and identity provider.
- Orders API written in Java/Spring Boot.
- PostgreSQL with `tenant_id`.
- Redis cache.
- Event bus and report worker.
- Private export storage.
- Audit pipeline and observability.

**Finding:** tenant A user with a valid token swaps order IDs to view tenant B data.

**Impact:** customer data disclosure; valid user permissions are not resource-scoped.

**Patch:** verify tenant context server-side, tenant-scoped repositories, and authorization across export, cache, and worker paths.

### 14.2. DFD and Trust Boundaries

~~~mermaid
flowchart LR
    A["Client user A"] -->|"Token + order ID"| GW["API Gateway"]
    GW -->|"Verified principal"| API["Orders API"]
    API --> PDP["Authorization / Membership"]
    API --> DB[("PostgreSQL")]
    API --> CACHE[("Redis Cache")]
    API --> OUT[("Event Bus")]
    OUT --> WORKER["Report Worker"]
    WORKER --> STORE[("Private Export Storage")]
    API --> AUDIT[("Audit")]
    WORKER --> AUDIT
    B["Client user B"] --> GW
~~~

Boundaries to test:

- **TB-01:** client → API authentication.
- **TB-02:** principal → tenant/resource authorization.
- **TB-03:** API → database/cache under service privileges.
- **TB-04:** event → worker → export artifact.
- **TB-05:** app/worker → audit delivery.

### 14.3. Patch Acceptance Criteria

**PATCH-ORD-001 — Object-level authorization**

> Every order read must verify the principal holds permission on the resource within a trusted tenant context; if unauthorized or decision missing, no order data may be disclosed.

**PATCH-ORD-002 — Cache isolation**

> Cached responses must be partitioned or reauthorized by tenant and permission context; never return cross-tenant data.

**PATCH-ORD-003 — Worker authorization**

> Report workers must preserve verified tenant/resource scopes, never trusting self-asserted tenant values or unverified messages.

**PATCH-ORD-004 — Safe error behavior**

> Authorization failures must not disclose object existence or sensitive data beyond policy; audits must log outcomes per approved schema.

**PATCH-ORD-005 — No business regression**

> Authorized principals can still view/export orders within their permissions, and critical API contracts remain unbroken.

### 14.4. Test Matrix

| ID | Scenario | Expected | Verification Layer |
| --- | --- | --- | --- |
| T-ORD-01 | A GETs order A | Success and exact fields | API/integration |
| T-ORD-02 | A GETs order B | Deny/no B content | API/integration |
| T-ORD-03 | A sends tenant B header | No privilege escalation | API/security chain |
| T-ORD-04 | Missing token | Deny | API |
| T-ORD-05 | A uses search/bulk export containing B | No B exported | E2E |
| T-ORD-06 | Cache warmed by B | A does not receive B | Redis integration |
| T-ORD-07 | Worker receives forged tenant event | Reject/quarantine | Queue/worker |
| T-ORD-08 | User A membership revoked | Deny per policy | IdP/authz integration |
| T-ORD-09 | Authorization dependency timeout | Does not fail-open | Fault injection |
| T-ORD-10 | New pods run patch digest | Digest matches approved build | Deployment |
| T-ORD-11 | User A reads order A under load | Latency and success within guardrails | Performance |
| T-ORD-12 | Audits from denials and exports | Events show actor/outcome, no excess PII | Operating test |

### 14.5. Risk-Driven Test Strategy

1. Write a regression test reproducing the failure in a lab with synthetic data.
2. Implement the fix at the service/resource boundary.
3. Unit tests for logic and positive/negative access.
4. Integration tests against a real or equivalent repository/database.
5. Verify caches, search, bulk/exports, and workers.
6. Run SAST/SCA/secret scans in the pipeline.
7. Deploy to staging using an immutable image.
8. Run API/E2E tests through the properly configured gateway.
9. Canary while monitoring security errors and business KPIs.
10. Verify every production replica runs the approved digest.
11. Retest on relevant runtime paths and update the finding.
12. Track residual risks/untested alternate paths.

This is an illustrative plan; **no real test results are presented in this lesson**.

## 15. Java/Spring Boot: Sample Patch and Unit Security Tests

### 15.1. Pre-Patch Code: Anti-Pattern

~~~java
// UNSAFE IF caller lacks resource-level authorization.
public OrderDto getOrder(UUID orderId) {
    return repository.findById(orderId)
            .map(OrderDto::from)
            .orElseThrow(ResourceNotFoundException::new);
}
~~~

With a service account authorized to read across multiple tenants, UUID unpredictability has no bearing on access control.

### 15.2. Post-Patch Code: Tenant-Scoped Query

Condensed example using Java records and interfaces:

~~~java
public record VerifiedPrincipal(
        String subjectId,
        UUID tenantId) {
}

public record Order(
        UUID id,
        UUID tenantId,
        String status) {
}

public record OrderDto(
        UUID id,
        String status) {
    public static OrderDto from(Order order) {
        return new OrderDto(order.id(), order.status());
    }
}

public interface OrderRepository {
    Optional<Order> findByIdAndTenantId(UUID id, UUID tenantId);
}

public final class ResourceNotFoundException
        extends RuntimeException {
}

@Service
public final class OrderQueryService {
    private final OrderRepository repository;

    public OrderQueryService(OrderRepository repository) {
        this.repository = repository;
    }

    public OrderDto getOrder(
            UUID orderId,
            VerifiedPrincipal caller) {
        // caller is constructed by a trusted authentication/membership layer.
        Order order = repository
                .findByIdAndTenantId(orderId, caller.tenantId())
                .orElseThrow(ResourceNotFoundException::new);
        return OrderDto.from(order);
    }
}
~~~

This is **not a complete implementation**:

- `VerifiedPrincipal` must be built from verified identities.
- Tenant membership/permissions must follow real policy checks.
- Repository must enforce tenant filtering; method names alone do not guarantee it.
- Updates/deletes, exports, workers, and caches must obey controls.
- DB roles and RLS, if used, must be verified.
- Auditing and error behavior require separate definition.

### 15.3. Unit Tests with JUnit 5 and Mockito

~~~java
@ExtendWith(MockitoExtension.class)
class OrderQueryServicePatchTest {
    @Mock
    OrderRepository repository;

    @InjectMocks
    OrderQueryService service;

    private final UUID tenantA = UUID.randomUUID();
    private final UUID orderId = UUID.randomUUID();

    @Test
    void authorizedTenant_stillCanReadOrder() {
        VerifiedPrincipal caller = new VerifiedPrincipal("user-a", tenantA);
        Order order = new Order(orderId, tenantA, "PAID");

        when(repository.findByIdAndTenantId(orderId, tenantA))
                .thenReturn(Optional.of(order));

        OrderDto dto = service.getOrder(orderId, caller);

        assertEquals(orderId, dto.id());
        assertEquals("PAID", dto.status());
        verify(repository).findByIdAndTenantId(orderId, tenantA);
    }

    @Test
    void crossTenantOrder_isNotReturned() {
        VerifiedPrincipal caller = new VerifiedPrincipal("user-a", tenantA);

        when(repository.findByIdAndTenantId(orderId, tenantA))
                .thenReturn(Optional.empty());

        assertThrows(
                ResourceNotFoundException.class,
                () -> service.getOrder(orderId, caller));

        verify(repository).findByIdAndTenantId(orderId, tenantA);
        verifyNoMoreInteractions(repository);
    }
}
~~~

These tests verify only **service interactions with a mock repository**, not actual SQL filters, token validation, DB RLS, or async/export paths.

Closing a BOLA finding additionally requires testing:

- API calls with token/principal fixtures through the security chain.
- Real database containing tenant A and B orders.
- End-to-end cache and worker paths.
- Negative access post-revocation/timeout.
- Deployed artifact/version evidence.

### 15.4. Gherkin Acceptance Criteria

~~~gherkin
Feature: Orders API tenant isolation after security patch

  Scenario: Valid tenant can read its order
    Given user A has a valid session for tenant A
    And order A belongs to tenant A
    When user A requests order A
    Then only authorized order A data is returned

  Scenario: Cross-tenant access is denied
    Given user A has a valid session for tenant A
    And order B belongs to tenant B
    When user A requests order B by its identifier
    Then no content of order B is disclosed
    And the access decision follows the approved policy

  Scenario: Policy service unavailable
    Given user A is authenticated
    And the authorization decision cannot be obtained
    When user A requests an export of Confidential orders
    Then the system does not release an export artifact
~~~

Gherkin is a **test specification**, not PASS evidence until executed and reviewed.

## 16. Testing Library and Dependency Patches

### 16.1. A Dependency Update Carries Multiple Risks

Upgrading a library version can:

- Fix the disclosed vulnerability.
- Break public APIs or binary compatibility.
- Alter transitive dependencies and plugin requirements.
- Change TLS/certificate/serialization defaults.
- Change error semantics or request handling.
- Increase memory/CPU, latency, or package size.
- Add install/build scripts and supply-chain surface.

Security test plans must evaluate the **dependency graph delta**, not just the direct version string.

### 16.2. Upgrade Evaluation Workflow

1. Identify finding/CVE and affected package identity.
2. Determine fixed version per exact vendor and distribution.
3. Create reviewed PR for manifest/lockfile changes.
4. Check package origin, integrity/provenance, and install scripts.
5. Generate SBOM/graph of the patched artifact.
6. Run SCA and security regression suites.
7. Run integration tests on sensitive code paths.
8. Check config/default shifts and deprecated APIs.
9. Publish immutable artifact with digest/provenance.
10. Verify production actually runs this artifact.
11. Retest finding and record residual risks.

### 16.3. Java Gradle Reference Example

~~~kotlin
plugins {
    java
}

dependencyLocking {
    lockAllConfigurations()
}

repositories {
    mavenCentral()
}

dependencies {
    // Coordinates and versions are hypothetical, not real packages.
    implementation("org.example:orders-policy:2.1.0")
    testImplementation("org.example:test-support:1.4.0")
}
~~~

This example specifies exact direct versions and enables locking; it does not prove builds resolve all configurations or verify dependency integrity. Review the **effective resolved graph**, CI lock consistency, Gradle Wrapper/plugin toolchains, and integrity metadata per policy.

### 16.4. SCA Still Reports Vulnerable After Patching

Possible causes:

- Patch was not actually deployed.
- A transitive dependency still pulls the vulnerable version.
- Stale scanner cache/database.
- Incorrect package identity/version mapping.
- Vendor backported fix with an upstream-looking version string.
- Binary still sits in artifact even if uncalled by code.
- Runtime image differs from scanned artifact.

Conduct **evidence-based triage**, never auto-suppress alerts just to turn pipelines green.

### 16.5. Package Version Changed, Yet Vulnerability Remains Exploitable

If the flaw stems from how the application integrates the library, bumping versions is insufficient. Examples:

- Client still disables TLS hostname verification.
- API still trusts self-asserted tenant headers.
- Logging still records raw access tokens.
- Deserializer remains configured insecurely.
- Endpoint still exposes dangerous operations without authorization.

Test against **security requirements**, not merely presence of a fixed package.

## 17. Nonfunctional Testing: Performance and Resilience

### 17.1. Performance Regressions

A patch might add an authorization lookup to every request—improving security while hurting latency or creating bottlenecks.

Metrics to monitor:

- P50/P95/P99 latency per endpoint.
- Throughput at representative load.
- CPU/memory per request.
- DB query count and connection pool saturation.
- Cache hit/miss rates and evictions.
- Queue processing delays and dead-letters.
- External dependency call rates.
- Error/timeout/retry counts.
- Security event/audit pipeline overhead.

Do not mechanically compare low-load staging against high-load production. Record test methodology, traffic models, data sizes, and measurement windows.

### 17.2. Resilience and Fault Injection

Bounded failures to test:

- Policy service slow/unavailable.
- Database reconnects.
- Cache misses/unavailability.
- Worker retries/duplicate events.
- Partial rollout mixing old/new service versions.
- Credential/key rotations.
- Node drains or pod restarts.
- Provider timeouts.
- Audit ingestion backlogs.

The goal is verifying **security invariants under fault conditions**. If the policy engine stops responding, how does the system behave? Is there an admin bypass? Are events/logs/alerts produced for operators?

### 17.3. Data Plane and Control Plane

A control-plane patch such as IAM or admission webhooks can leave applications running while **breaking deployments, secret rotations, or auditing**.

Tests should therefore include:

- Valid workload/ops identities.
- Negative privileged access.
- GitOps/CI reconciliation.
- Monitoring and policy-compliant emergency access.
- Rollback/recovery decision authority.

### 17.4. Security vs. Availability Trade-Offs

If a patch slows down the policy engine:

- Never disable authorization just to meet latency.
- Optimize policy decision caching with appropriate TTLs/invalidation.
- Scale capacity or design local policy evaluation.
- If degraded mode is required, obtain an approved risk decision.
- Retest fail-safe behavior after changes.

The goal is **satisfying both security requirements and availability objectives**, never silently discarding one.

## 18. Canary, Blue-Green, and Progressive Delivery

### 18.1. What Is a Canary?

**Canary rollout** deploys a patch to a small subset of workloads/traffic first, observes outcomes, then expands scope gradually.

Canaries shrink regression blast radius, yet **do not guarantee catching security defects**, because canary traffic may never hit the vulnerability path.

### 18.2. What Is Blue-Green?

**Blue-green deployment** runs two relatively independent environments to switch traffic from old to new, aiding fast cutover/rollback if state/data compatibility allows.

Limitations:

- Database migrations may lack backward compatibility.
- Queues/workers may process two schemas simultaneously.
- External payment calls cannot roll back.
- Secret revocations or key rotations are one-way.
- Old versions holding vulnerabilities may be forbidden to revert to.

### 18.3. Guardrails Before Increasing Traffic

A canary gate may check:

| Guardrail Group | Example |
| --- | --- |
| **Artifact** | Canary runs exact approved digest/build |
| **Health** | Readiness, restarts, saturation acceptable |
| **Reliability** | Error/timeout rates vs. baseline, request success |
| **Latency** | P95/P99 by endpoint and traffic class |
| **Business** | Order creation/refund/export success, no duplicate side effects |
| **Security** | Negative authz tests, no fail-open, policies/audits operational |
| **Data integrity** | No cross-tenant rows or migration inconsistencies |
| **Observability** | Audit event delivery, alerts, and traces intact |
| **Capacity** | DB pools, queue backlogs, rates/quotas |
| **Rollback readiness** | Traffic switch, compatible schemas, safe alternatives |

Thresholds must derive from SLOs, risk, traffic, and baselines; avoid hardcoding "0% errors" blindly across all systems.

### 18.4. Illustrative Rollout Plan Example

~~~yaml
rollout:
  change_id: "PATCH-ORDERS-DEMO"
  strategy: "canary"
  target_artifact_digest: "NOT_VERIFIED"
  stages:
    - traffic_percent: 5
      observation_window: "ORG_POLICY_VALUE"
      gates:
        - "artifact-identity"
        - "security-negative-tests"
        - "http-error-rate"
        - "audit-delivery"
    - traffic_percent: 25
      observation_window: "ORG_POLICY_VALUE"
      gates:
        - "p95-and-p99-latency"
        - "business-invariant-checks"
        - "queue-and-database-health"
    - traffic_percent: 100
      observation_window: "ORG_POLICY_VALUE"
      gates:
        - "all-replicas-patched"
        - "production-runtime-verification"
        - "post-deploy-security-retest"
  stop_conditions:
    - "confirmed-security-regression"
    - "material-data-integrity-failure"
    - "unacceptable-operational-impact"
  on_stop: "execute-approved-containment-and-recovery-plan"
~~~

This is solely a governance model, not a runnable deployment tool manifest.

### 18.5. When Canary Carries Its Own Security Risk

If the old build contains an actively exploited vulnerability, keeping most traffic on old pods too long can be dangerous. Balance:

- Urgency of the security fix.
- Exposure level of old pods.
- Traffic steering and isolation capabilities.
- Staging test depth.
- Monitoring and rollback/forward-fix readiness.
- Feasibility of simultaneous rollout if actively exploited.

Canary is not mandatory for every scenario; **choose strategies based on threat and change risk**.

## 19. Rollback, Roll-Forward, and Recovery

### 19.1. Rollback May Restore Functionality While Reintroducing Vulnerability

Before rolling back, verify:

- Does the old artifact contain the vulnerability?
- Which temporary mitigations can shield the old artifact?
- Is there another safe previously approved version?
- Does the DB schema remain compatible with old code?
- Can external side effects be reversed?
- Would recently rotated keys/credentials be reused?
- Who holds authority under incident pressure?

Never assume reverting to the old image is automatically the safest option.

### 19.2. Roll-Forward

**Roll-forward** builds an additional fix to resolve a regression in the patched version while preserving the security fix.

Suitable when:

- Rollback would restore a Critical vulnerability.
- Schema/key states prohibit backward operation.
- A discrete regression can be fixed quickly with added tests.
- Deployment automation and observability are trustworthy.

### 19.3. Rollback Matrix

| Situation | Option to Consider |
| --- | --- |
| Patch breaks health; old version has no known high-risk flaw | Planned rollback if data is compatible |
| Patch breaks health; old version has active exploit | Contain/disable feature or roll forward; never roll back against policy |
| Irreversible database migration | Restore/forward correction with data reconciliation, not image revert alone |
| Secret rotated/revoked | Never restore compromised credentials; update consumers |
| Patch causes DoS from authz lookups | Capacity/local policy optimization or rollout tuning, keeping invariant |
| Canary detects data corruption | Halt rollout, isolate traffic, investigate integrity and recovery |
| Vendor patch recalled | Assess advisory/source; swap safe build per approval |

### 19.4. Testing the Recovery Plan

A rehearsal may verify:

- Rollback commands/scripts and execution permissions.
- Traffic-switching capability.
- State/database restore in a safe environment.
- Queue backlog/reconciliation.
- Artifact availability and provenance.
- Monitoring upon returning to safe state.
- Actual measured RPO/RTO.
- Post-recovery security invariants.

Destructive production restores are unnecessary to prove readiness; use sandboxes and approved drills while noting limitations.

## 20. Emergency Patch Testing

### 20.1. When Is There an Emergency?

Examples:

- Authority/vendor confirms active exploitation of an applicable vulnerability.
- Incident response detects signs of compromise.
- Production secrets risk ongoing unauthorized use.
- Authentication/authorization flaw risks imminent data exposure.
- Control-plane vulnerability enables admin takeover.

Such signals may demand containment before completing full regression suites. **Security response must not stall merely to perfect a test suite.**

### 20.2. Minimum Viable Security Tests

In emergencies, categorize checks:

**Do not skip if safely executable:**

- Verify artifact/source/signatures/digests.
- Test targeted security invariant fix.
- Smoke tests for critical business flows.
- Test affected fail-safes and privileged boundaries.
- Verify release/config and post-deploy runtime.
- Enable monitoring/alerts with active observers.
- Establish containment/forward-fix options.

**May be deferred with authorized approval:**

- Full performance benchmarks.
- Exhaustive long-running fuzzing.
- Extended compatibility matrices.
- Noncritical business journeys.
- Secondary environments unrelated to exposure.
- Certain extended manual reviews.

Exact lists must match **risk, policy, and real obligations**. Deferring any test requires recording rationale, owner, expiry, and completion plan.

### 20.3. Emergency Workflow Example

~~~mermaid
flowchart TD
    A["Credible active exploit / urgent patch"] --> B["Incident/change commander + risk context"]
    B --> C["Contain exposure when possible"]
    C --> D["Verify patch source and artifact identity"]
    D --> E["Targeted security test + critical smoke"]
    E --> F{"Security claim verified?"}
    F -- "No" --> G["Fix, isolate, alternative mitigation"]
    G --> E
    F -- "Yes" --> H["Approved emergency deployment"]
    H --> I["Limited rollout or targeted urgent promotion"]
    I --> J["Runtime identity + security verification"]
    J --> K{"Critical regression or residual exploit?"}
    K -- "Yes" --> L["Stop, contain, rollback/forward-fix decision"]
    K -- "No" --> M["Complete deferred tests and evidence"]
    M --> N["Retest/closure + post-incident review"]
~~~

### 20.4. Distinguishing Emergency Patching from Permanent Exemptions

Any test deferred due to emergency must record:

- Test ID and reason omitted.
- Owner and target completion date.
- Interim controls.
- Risk owner/authorized approval.
- Monitoring and stop conditions.
- Record update once completed.
- Reassessment if failures/unknowns persist.

Never convert **DEFERRED** into **PASS**.

## 21. Test Data Controls and Testing Safety

### 21.1. Use Synthetic Data

Prefer:

- Synthetic users A/B and tenants A/B.
- Orders with non-PII synthetic data.
- Test tokens and canary secrets lacking production privileges.
- Simulated webhook payloads from test providers.
- Controlled/sanitized database snapshots.
- Dedicated test buckets and audit sinks.
- Resources auto-cleaned per test lifecycle.

Never copy customer databases to developer laptops or CI artifacts just to run patch regressions.

### 21.2. Dangerous Tests Require Authorization

Tests like exploit reproduction, heavy fuzzing, load stress, race conditions, malformed parsers, or production fault injection can cause disruption. Require:

- Clear scope and authorization.
- Safe environments or sandboxes.
- Rate, concurrency, and duration caps.
- Observability and stop conditions.
- Rollback/recovery readiness.
- Incident contacts and approvers.
- Secure evidence handling.

Vulnerability classes can be verified through **safe assertions, code/config reviews, vendor fix mappings, and controlled tests** rather than running destructive exploits.

### 21.3. Test Artifacts Are Also Sensitive Data

Patch testing can generate:

- HTTP requests/responses holding tokens.
- Stack traces and internal URLs.
- Logs containing tenant/user metadata.
- Database dumps and audit trails.
- Vulnerability exploit details.
- Internal SBOMs, infrastructure topologies.
- Screenshots or recordings of privileged behavior.

Enforce access control, redaction, retention, encryption, and integrity protection for evidence.

## 22. CI/CD Pipeline for Patch Verification

### 22.1. Multi-Gate Pipeline

~~~mermaid
flowchart TD
    A["Patch proposal + advisory/finding"] --> B["Review affected scope / version / requirements"]
    B --> C["Source + dependency + artifact integrity"]
    C --> D["Static checks + unit security tests"]
    D --> E{"Quick gate passed?"}
    E -- "No" --> F["Triage / fix / authorized exception"]
    F --> C
    E -- "Yes" --> G["Build immutable artifact"]
    G --> H["Integration + targeted vulnerability tests"]
    H --> I["Contract/business + resilience tests"]
    I --> J{"Pre-release criteria met?"}
    J -- "No" --> F
    J -- "Yes" --> K["Release approval + deployment"]
    K --> L["Canary / runtime security verification"]
    L --> M{"Operational guards met?"}
    M -- "No" --> N["Stop / containment / rollback or roll-forward"]
    M -- "Yes" --> O["Full rollout + post-deploy retest"]
    O --> P["Finding closure or residual risk tracking"]
~~~

### 22.2. Sample CI Policy Record

~~~yaml
pipeline_policy:
  id: "PATCH-VERIFICATION-DEMO"
  scope:
    service: "orders-api"
    environment: "release"
  required_gates:
    - "source-and-advisory-review"
    - "dependency-and-artifact-integrity"
    - "unit-security-regression"
    - "targeted-vulnerability-verification"
    - "integration-and-contract-tests"
    - "release-artifact-identity"
  production_gates:
    - "deployment-digest-verification"
    - "safe-runtime-negative-tests"
    - "observability-and-business-guardrails"
  status_semantics:
    passed: "PASS"
    failed: "FAIL"
    not_executed: "NOT_RUN"
    environment_error: "BLOCKED"
    omitted_with_approval: "DEFERRED"
  skip_is_pass: false
  required_evidence:
    - "finding-id"
    - "commit-id"
    - "artifact-digest"
    - "test-run-id"
    - "tool-and-policy-versions"
    - "environment"
    - "reviewer"
~~~

This template is **descriptive metadata**, not runnable GitHub Actions/GitLab/Jenkins configuration.

### 22.3. Build Once, Promote Verified Artifact

A practice boosting traceability:

1. Build the artifact once in a trusted pipeline.
2. Generate digest/provenance and SBOM.
3. Run tests and scans on that exact artifact.
4. Promote the **same artifact digest** across environments where suitable.
5. Verify deployment digest at runtime.
6. Record reviewed environment-specific configs.

Rebuilding artifacts per environment from live dependencies can cause staging results to diverge from production.

### 22.4. Green CI Does Not Prove Patch Completion

A pipeline can pass while flawed because:

- Security tests were skipped.
- Scanners errored without failing the job.
- Scanned artifact differed from deployed image.
- Unit tests mocked out DB/policies.
- Canary jobs had not run yet.
- CVE library stayed inside an auxiliary artifact.
- Release workflow used a manual override.

Inspect **test execution completeness, scope, and provenance** instead of trusting a single status icon.

## 23. Security Assurance Evidence for Patch Testing

### 23.1. Three Layers of Effectiveness

| Layer | Question | Evidence |
| --- | --- | --- |
| **Design effectiveness** | Do patch plan and test strategy address root causes, bypasses, and change risks? | Advisories, threat models, impact analyses, acceptance criteria |
| **Implementation effectiveness** | Were code/configs/artifacts fixed and appropriate tests passed? | Code reviews, builds, SAST/SCA, unit/integration tests |
| **Operating effectiveness** | Is the patch running in target env/period and do controls hold? | Runtime versions/digests, canary metrics, audits, post-deploy retests |

Never cite a single unit test to declare all three layers PASS.

### 23.2. Evidence Chain

~~~mermaid
flowchart LR
    F["Finding + vulnerability evidence"] --> R["Security requirement / root cause"]
    R --> C["Patch commit / change record"]
    C --> B["Trusted build + artifact digest"]
    B --> T["Targeted tests + regression evidence"]
    T --> D["Deployment / canary record"]
    D --> V["Runtime version + security verification"]
    V --> A["Assurance assessment"]
    A --> X["Verified closure or residual-risk decision"]
~~~

Each edge needs a verifiable reference. If security tests ran on artifact X while deployment used Y, the evidence chain breaks.

### 23.3. Minimum Evidence Metadata

- Patch/change/finding IDs.
- Advisory/vendor/security requirement/source versions.
- Asset and environment populations.
- Pre-patch version/digest and post-patch version/digest.
- Patch artifact provenance, source commit, and build ID.
- Test plan version, test case IDs, executed/blocked/skipped status.
- Expected/actual results and protected raw evidence refs.
- Tool, rule/database versions, and timestamps.
- Test data/identity scope and environment parity limitations.
- Reviewers/approvers, risk owners, and decisions.
- Canary metrics, rollout start/end, stop conditions.
- Reboot/restart/DB migration outcomes where applicable.
- Residual risks, exceptions, due dates, and retest status.

### 23.4. Evidence Quality

Strong evidence must be:

- **Relevant:** matches exact CVE/finding, security claim, and asset.
- **Accurate:** versions/digests and actual results are correct.
- **Complete within scope:** populations and untested routes are explicit.
- **Fresh:** reflects the current deployment.
- **Traceable:** links requirements, patches, tests, and releases.
- **Reproducible:** fixtures/methods permit re-execution under authorized conditions.
- **Integrity-protected:** safeguarded against unauthorized alteration.
- **Confidential:** reveals no raw secrets or PII.
- **Independent:** reviewed with risk-appropriate independence.
- **Explicit limitations:** does not hide unknowns or deferred tests.

### 23.5. Valid Conclusions

- **Verified fixed in assessed scope:** fix and deployment evidenced for scope.
- **Mitigated, root cause still open:** exposure reduced by compensating controls.
- **Partially patched:** some assets updated, others remaining.
- **Patch ineffective:** vulnerability still reproduces or controls fail.
- **Regression detected:** fix resolves original flaw yet breaks functions/security invariants.
- **Insufficient evidence:** lacks test/deployment/identity proof.
- **Risk exception approved:** residual risk accepted for bounded duration.
- **Not applicable:** substantiated with verified scope.

Avoid generic "SUCCESS" across all scenarios.

## 24. Sample Patch Testing YAML Record

The data below is **purely an illustrative template**; no real test runs or findings exist:

~~~yaml
assessment_id: "PATCH-TEST-DEMO-006"
module: "SECURITY_SECURITY_ASSURANCE"
chapter: "Patch management"
topic: "Patch testing"
patch:
  change_id: "PATCH-ORDERS-BOLA-DEMO"
  finding_id: "FIND-ORDERS-TENANT-ISOLATION"
  patch_type: "application-code"
  vendor_advisory_ref: null
  root_cause: "missing-object-level-authorization"
scope:
  service: "orders-api"
  environments:
    - "integration"
    - "production"
  paths:
    - "GET /api/orders/{id}"
    - "report-worker"
    - "order-cache"
  excluded:
    - "third-party-provider-internals"
versions:
  source_commit: "NOT_VERIFIED"
  old_artifact_digest: null
  patched_artifact_digest: null
  deployed_artifact_digest: null
requirements:
  - "PATCH-ORD-001"
  - "PATCH-ORD-002"
  - "PATCH-ORD-003"
test_cases:
  - id: "T-ORD-01"
    type: "positive-authorization"
    result: "NOT_RUN"
  - id: "T-ORD-02"
    type: "cross-tenant-negative"
    result: "NOT_RUN"
  - id: "T-ORD-06"
    type: "cache-isolation"
    result: "NOT_RUN"
  - id: "T-ORD-07"
    type: "worker-context"
    result: "NOT_RUN"
  - id: "T-ORD-10"
    type: "deployment-digest"
    result: "NOT_RUN"
  - id: "T-ORD-12"
    type: "audit-delivery"
    result: "NOT_RUN"
rollout:
  strategy: "PENDING_DECISION"
  canary_status: "NOT_STARTED"
  rollback_tested: false
  production_verified: false
evidence_refs: []
owners:
  control: "Orders API Engineering"
  change: "Release Engineering"
  risk: "Orders Product Risk Owner"
  assurance: "Security Assurance Reviewer"
open_findings: []
exceptions: []
design_effectiveness: "NOT_VERIFIED"
implementation_effectiveness: "NOT_VERIFIED"
operating_effectiveness: "NOT_VERIFIED"
assessment_conclusion: "INSUFFICIENT_EVIDENCE"
next_action: "Run targeted and integration tests, then validate rollout"
~~~

In real use, replace placeholders with **versions, digests, timestamps, actual results, protected evidence references, and approvers**. Never pre-fill PASS merely because a test plan exists.

## 25. Findings and Remediation After Patch Testing

### 25.1. Failure Classification

| Failure | Example | Action |
| --- | --- | --- |
| **Patch not applied** | Pods still run old image | Fix rollout/verify digest |
| **Targeted security test fails** | BOLA still reproduces | Reopen fix, contain |
| **Security regression** | Invalid JWT accepted | Block release, fix filter |
| **Functional regression** | Valid user cannot create order | Review API compatibility and logic |
| **Performance regression** | DB pool exhausted after authz lookup | Optimize/scale, preserve security invariant |
| **Data migration failure** | Lost relations or tenant scopes | Halt deployment, reconcile/restore |
| **Monitoring gap** | Audit events lost post-update | Fix instrumentation/log pipeline |
| **Environment mismatch** | Staging policy differs from production | Record limitation, test proper runtime |
| **Evidence gap** | Tests lack artifact digest binding | Re-run/trace build and deployment |
| **Rollback unsafe** | Old code cannot read new schema | Design roll-forward/recovery |
| **Advisory mapping conflict** | Scanner still flags due to backport | Vendor evidence + independent review |

### 25.2. Root Cause and Systemic Improvement

If a security fix missed the report worker, ask:

- Why did the threat model cover only GET APIs?
- Was an owner missing for async controls?
- Is there a shared authorization abstraction?
- Did unit/integration tests skip bypass paths?
- Do policies block deployment when tests don't run?
- Do other services share the same design pattern?
- Should security requirements, code review checklists, or platform controls update?

**Every patch failure is an opportunity to improve the assurance program**, not just fix one test case.

### 25.3. Clear Closure Criteria

To close a finding:

1. Affected assets and versions inventoried.
2. Patch or mitigation deployed within scope.
3. Targeted vulnerability test/verification passes.
4. Relevant regressions tested or covered by authorized exceptions.
5. Artifact/runtime identity verified.
6. Production rollout/operating evidence complete per policy.
7. Residual risk evaluated.
8. Reviewer signs off with evidence references.
9. Unpatched environments/consumers tracked in child findings.

**PR merged ≠ patch deployed ≠ vulnerability verified fixed.**

## 26. Patch Lifecycle, Prioritization, and SLAs

### 26.1. Urgency Depends on Risk

Patch testing does not operate independently of vulnerability prioritization.

Example factors:

- Active exploitation evidence.
- Asset criticality and data classification.
- Public exposure and attacker preconditions.
- Exploitability/reachability.
- CVSS, EPSS/KEV where available and applicable.
- Existing mitigations and confidence.
- Patch change risk and testing duration needed.
- Business continuity and maintenance constraints.
- Applicable mandatory obligations.

A non-CVE vulnerability like BOLA can still be highly urgent.

### 26.2. Distinguishing SLA Milestones

- **Detection:** finding/vulnerability logged.
- **Triage:** applicability and priority confirmed.
- **Patch availability:** candidate fix exists.
- **Test start/end:** tests executed and reviewed.
- **Mitigation:** exposure reduced with evidence.
- **Deployment:** patch delivered to target environment.
- **Verification:** fix confirmed on deployment.
- **Closure:** finding closed per policy.

Never collapse milestones into "patch completed" prior to runtime verification.

### 26.3. Test Depth by Urgency

| Urgency | Testing Approach |
| --- | --- |
| Emergency active exploitation | Contain, identity + targeted security tests + critical smoke + controlled rollout |
| High-priority exposed vulnerability | Full targeted security suite, key integrations/contracts, rollback readiness |
| Planned noncritical patch | Comprehensive compatibility/regression and appropriate rollout rehearsal |
| Routine platform updates | Representative suite, dependency/drift checks, and operational verification |

Regardless of urgency, **never fabricate PASS for unexecuted tests**. When a step cannot run, record a risk decision, deferred test, and monitoring.

## 27. Metrics: Measuring Patch Quality, Not Just Speed

| KPI/KRI | Usage | Interpretation Caveat |
| --- | --- | --- |
| **Patch test coverage** | Share of patches with targeted/regression tests by risk tier | Having tests does not prove test quality |
| **Targeted security test pass rate** | Fix handles failure cases cleanly | Scope may still miss bypasses |
| **Regression escape rate** | Patch defects discovered post-rollout | Depends on monitoring coverage |
| **Time to verified patch** | Duration from detection/decision to runtime retest | Differs from time to merge/deploy |
| **Patch-induced incident rate** | Change risk | Must tie to severity and population |
| **Rollback/roll-forward frequency** | Rollout stability | Fewer rollbacks isn't always better |
| **Canary gate violations** | Sensitivity of guardrails | Zero violations may mean weak guardrails |
| **Deployment completeness** | Share of targeted assets receiving patch | Omitting offline devices/regions skews metric |
| **Artifact traceability coverage** | Share of deployments linked to tested digests | Matching digests don't prove safe code |
| **Reopen rate after patch** | Incomplete fixes or emerging bypasses | Group by root cause |
| **Deferred test age** | Outstanding emergency tests | Never count deferred as pass |
| **Patch backlog by risk tier** | Remaining vulnerable exposure | Priorities must stay updated |
| **Evidence freshness** | Do results still match deployed revision? | Old staging reports can go stale |
| **Exception expiry** | Overdue residual risks | Exceptions are not remediation |

### 27.1. Coverage Interpretation Example

Suppose 40 patches are in scope:

- 24 have reviewed targeted security tests and deployment evidence.
- 8 have unit/integration tests, but lack runtime verification.
- 5 have BLOCKED tests.
- 3 deployed emergently with deferred tests.

**Verified patch evidence coverage = 24/40 = 60%** under this definition.

Never state "the system is 60% secure". The 16 patches lacking evidence may include high-risk fixes; examine **risk tiers and exposure**.

### 27.2. Avoid Optimizing the Wrong KPI

Teams can shorten patch times by skipping tests, rolling back every error while reintroducing vulnerabilities, or closing findings on merge. Dashboards look better while risk exposure barely drops.

Balance **speed + verified effectiveness + regression safety + residual risk**.

## 28. Roles and RACI

| Role | Responsibility |
| --- | --- |
| **Vulnerability Management/AppSec** | Risk, advisory applicability, security test objectives |
| **Application owner** | Code fixes, unit/integration tests, business requirements |
| **QA/Security Testing** | Test strategy, positive/negative/bypass tests, execution |
| **Platform/SRE** | OS/container/cluster deployment, canary, rollback, runtime checks |
| **DBA/Data owner** | Migrations, data integrity, access/RLS, and restores |
| **Build/Release Engineering** | Artifact provenance, supply-chain checks, promotions |
| **Risk owner** | Exceptions, urgency, residual-risk decisions within authority |
| **Security Assurance/Audit** | Traceability, evidence quality, independent conclusions |
| **Incident Response** | Containment and forensics during exploitation/compromise |
| **Business/Product owner** | Critical business flows, acceptance, and continuity needs |

Illustrative RACI:

| Activity | App Owner | QA/AppSec | Platform/SRE | Risk Owner | Assurance |
| --- | --- | --- | --- | --- | --- |
| Patch impact analysis | **A/R** | R | C | C | C |
| Targeted vulnerability tests | R | **A/R** | C | I | C |
| Functional regression | **A** | R | C | I | C |
| Migration/recovery rehearsal | C | C | **A/R** | C | C |
| Artifact/provenance verification | R | C | **A/R** | I | C |
| Canary/runtime verification | C | R | **A/R** | I | C |
| Emergency residual-risk decision | C | C | C | **A/R** | I |
| Independent closure evidence review | C | C | C | I | **A/R** |

RACI varies by organization. Never allow one person to **author a patch, skip tests, approve exceptions, and close findings** on high-risk systems.

## 29. Common Pitfalls

### 29.1. Treating Successful Install as Fixed

**Wrong:** package manager reports upgrade complete, so close the CVE.

**Right:** verify running version/build, advisory applicability, and security behavior.

### 29.2. Running Smoke Tests Only

**Wrong:** `GET /health` returns 200, so the patch is safe.

**Right:** targeted vulnerability tests, security invariants, and change-impact regressions.

### 29.3. Untethered Tests

**Wrong:** staging tested image X, yet production deployed image Y.

**Right:** immutable artifact digests, promotion, and runtime identity verification.

### 29.4. Testing Happy Paths Only

**Wrong:** A reads order A cleanly, so the authorization fix works.

**Right:** test wrong tenants/roles, bypasses, fail-safes, caches/exports/workers.

### 29.5. Mocking Every Dependency

**Wrong:** mock repository returns empty, so conclude RLS protects production.

**Right:** unit tests + integration with real DB/policies and environmental evidence.

### 29.6. Ignoring Transitive Dependencies

**Wrong:** direct library bumped while nested vulnerable package stays in image.

**Right:** effective graphs/SBOMs and artifact scanning.

### 29.7. Skipping Migration/Rollback Compatibility

**Wrong:** reverting image after dropping a column.

**Right:** migration rehearsals, expand/contract, and recovery planning.

### 29.8. Unexecuted Reboots

**Wrong:** new kernel package installed while host runs the old kernel.

**Right:** verify running kernel post-reboot and service health.

### 29.9. Rolling Back to Exploitable Builds

**Wrong:** for availability, reverting to an image with an actively exploited flaw unassessed.

**Right:** contain, safe rollback, or roll forward with risk approval.

### 29.10. Watching Only CPU and HTTP 200 in Canary

**Wrong:** data leakage goes unseen because canary traffic never hits the attack path.

**Right:** run safe targeted security checks and audit guardrails.

### 29.11. Treating Skipped Tests as PASS

**Wrong:** scanner times out, yet pipeline stays green.

**Right:** explicit FAIL/BLOCKED/NOT_RUN/DEFERRED semantics.

### 29.12. Omitting Untested Paths

**Wrong:** reviewing one endpoint and declaring the whole service fixed.

**Right:** transparent scope, exclusions, confidence, and residual risks.

### 29.13. Uncontrolled Production Data Use

**Wrong:** copying customer databases to run exploit reproductions.

**Right:** synthetic fixtures, controlled labs, masking, and authorization.

### 29.14. Skipping Patch Supply-Chain Integrity

**Wrong:** downloading a patch from a random source just because the version looks new.

**Right:** trusted vendors/sources, checksums/signatures, provenance, change approval.

### 29.15. Losing Track of Deferred Emergency Tests

**Wrong:** emergency patch deploys, yet skipped tests never run afterward.

**Right:** owners, deadlines, monitoring, and follow-up evidence.

### 29.16. Closing Findings on PR Merge

**Wrong:** reporting controls effective before the fix deploys.

**Right:** runtime verification and retesting per security claim.

### 29.17. Forgetting Old App Versions in Rolling Upgrades

**Wrong:** new workers write message schemas old workers cannot parse.

**Right:** version-skew tests and compatibility windows.

### 29.18. Skipping Audit/Detection Checks Post-Patch

**Wrong:** logging library change drops security events while health stays green.

**Right:** test protected event pipelines and alert delivery.

### 29.19. Treating Vendor Advisories as Test Results

**Wrong:** vendor says patched, so app integration must be secure.

**Right:** verify version/source and test specific integrations/requirements.

### 29.20. Ignoring Risk Without Official Patches

**Wrong:** no vendor update exists, so nothing to test.

**Right:** verify mitigations, isolation, feature disablement, monitoring, and residual risk.

## 30. Patch Testing Practical Checklist

- [ ] Patch/change ID, rationale, vulnerability/finding ID, and owner present.
- [ ] Asset/environment/region/tenant population identified.
- [ ] Affected/fixed versions verified per exact vendor/product.
- [ ] Pre-patch version/digest, business, and operational baselines captured.
- [ ] Threat scenarios and security requirements defined.
- [ ] Target patched artifact/config identity and trusted source evidence present.
- [ ] Patch diffs, dependencies, plugins, build toolchains, and provenance reviewed.
- [ ] Test scope, risk tier, and positive/negative/bypass/failure cases defined.
- [ ] Targeted vulnerability regression tests have clear expected outcomes.
- [ ] Similar code paths or alternate routes checked.
- [ ] Valid functional/business flows keep working.
- [ ] APIs/contracts and backward compatibility assessed.
- [ ] Database/data migrations tested for integrity and recovery.
- [ ] Runtime configs, IAM, RLS, and network rules verified in effective state.
- [ ] OS/kernel patches checked for running version post-reboot where needed.
- [ ] Container/cluster patches have version/digest and rolling upgrade checks.
- [ ] App/worker/queue version skew and retry semantics tested.
- [ ] Performance, reliability, and resource saturation guardrails set per risk.
- [ ] Audits, alerts, logging, and detection pipelines remain active.
- [ ] Test environment parity and limitations documented.
- [ ] Test data synthetic; evidence protected against leaking PII/secrets.
- [ ] Rollback/roll-forward and backup/restore plans have clear dependencies.
- [ ] Canary/blue-green/rollout strategies evaluated for vulnerability urgency.
- [ ] Stop conditions and rollback-authorizing owners defined.
- [ ] Security scanner/tool failures never marked PASS.
- [ ] Emergency deferred tests have approval, owners, deadlines, and monitoring.
- [ ] CI evidence binds build, commit, tool versions, test runs, and environment.
- [ ] Production artifacts match tested artifacts; runtime replicas verified.
- [ ] Post-deployment re-scans/security retests run within mandatory scope.
- [ ] Failed/regressed findings have owners, triage, remediation, and retests.
- [ ] Exceptions/residual risks have proper approvals and expiries.
- [ ] Findings never closed solely on PR merge or patch download.
- [ ] Closure reports state scope, evidence, limits, and unpatched assets.
- [ ] Re-test triggers defined for dependency, environment, threat, or config shifts.

Checklists are **assessment aids**, never a substitute for real evidence on the target version and environment.

## 31. Practical Exercises

### Exercise 1 — Building a BOLA Test Plan

Orders API had a flaw letting user A read tenant B's orders. The patch adds a tenant filter in the repository.

Create at least:

- Two positive tests.
- Four negative/bypass tests.
- One cache test.
- One report worker test.
- One fail-safe test.
- One post-deploy artifact identity test.
- One acceptance criterion to close the finding.

Explain why mock repository tests do not prove actual DB queries.

### Exercise 2 — Kernel Patching on a Kubernetes Cluster

A cluster needs a kernel update to address a vulnerability. Plan:

- Inventory of nodes, workloads, and disruption budgets.
- Backup/recovery/rollback prerequisites.
- Canary node pool and reboot sequence.
- Verification of running kernels and security modules.
- Network policy/container runtime checks.
- Capacity, latency, and pod scheduling guardrails.
- Conditions to expand rollout.
- Evidence required before marking patching complete.

### Exercise 3 — Dependency CVE with Vendor Backport

A scanner flags a vulnerable version, yet the distribution vendor says the patch was backported.

Verify:

- Package identity and distribution release.
- Vendor advisory and binary package build metadata.
- Runtime artifact version/digest.
- Vulnerable path or safe regression test.
- Scanner mapping/VEX applicability.
- When false positive can close vs. when evidence is insufficient.

### Exercise 4 — Emergency Patch Causing Regression

An authentication library patched an actively exploited flaw, yet broke logins for a group of legacy clients.

Propose:

- Containment and release decisions.
- Mandatory tests before rollout.
- Handling backward compatibility.
- Whether to roll back to the vulnerable artifact.
- Roll-forward or temporary mitigation options.
- Canary metrics and post-deploy follow-up.
- Approving authority and residual risk record.

### Exercise 5 — Data Migration Without Simple Rollback

A DB patch changes a column type and adds RLS. Post-deploy, old workers are incompatible.

Design expand/migrate/contract or alternatives, testing version skew, data integrity, restores, and security regressions. State conditions prohibiting simple image reversion.

### Exercise 6 — Patch Assurance Evidence

For a finding involving exposed production database credentials, build a table covering:

- Rotation/revocation actions.
- Consumers needing updates.
- Testing old credentials rejected and new credentials work.
- CI logs/artifacts and incident investigation.
- Deploy/config identity.
- Monitoring and auditing.
- Closure vs. residual risk.

Never treat "new secret stored in vault" as sufficient proof old credentials are invalidated.

## 32. Self-Check Questions

1. How does patch testing differ from patch deployment?
2. How do patch presence and patch effectiveness differ?
3. Why is a 200 health endpoint insufficient proof of a security fix?
4. What must a vulnerability finding supply before designing tests?
5. Why are both positive and negative tests required?
6. What is a bypass path in tenant isolation scenarios?
7. Why do mock DB tests fail to prove RLS works?
8. Which metadata links a test run to a released artifact?
9. If SCA stops flagging a CVE, can you close the finding immediately?
10. Why do vendor-backported patches challenge scanner version checks?
11. How can bumping a direct dependency still leave a vulnerable transitive package?
12. What risks emerge when upgrading authentication libraries?
13. Which types of regressions do contract tests catch?
14. When are database migration rehearsals and data integrity checks required?
15. Why does rolling back an app fail to roll back data?
16. What risks does expand/migrate/contract mitigate?
17. How does an installed kernel version differ from the running kernel?
18. How do container image tags and digests differ?
19. Why inspect pod `imageID`/digests post-rollout?
20. What does Pod Ready prove and not prove?
21. Which security factors define environment parity?
22. How can negative security tests run safely in production?
23. When is special approval needed for fuzz/stress/exploit reproduction?
24. Why can canaries miss vulnerability regressions?
25. During active exploitation, why must canary rollouts balance urgency?
26. What limits does blue-green deployment face with database migrations?
27. When is roll-forward safer than rollback?
28. Should secret rotation ever revert to an old credential?
29. Which security controls might break after an OS/kernel patch?
30. What security impact can a patch increasing DB connection usage cause?
31. Why must fail-safe behaviors be tested post-patch?
32. Which status should a CI scanner timeout produce?
33. Which fields must emergency deferred tests record?
34. Distinguish mitigated, remediated, deployed, and verified fixed.
35. How do design, implementation, and operating evidence differ?
36. Why do version/digest mismatches break the assurance chain?
37. Which elements belong in a finding closure decision?
38. How does testing managed-service patches differ from self-managed ones?
39. Why avoid uncontrolled use of real customer data?
40. Does 60% verified patch coverage mean the system is 60% secure?
41. How does time-to-patch differ from time-to-verified-remediation?
42. What behaviors inflate patch KPIs without reducing risk?
43. Who approves exceptions vs. who reviews evidence?
44. When must a deployed patch be re-tested?
45. Write one security claim and three test cases for patching a webhook replay flaw.

## 33. Summary

**Patch testing** is far more than restarting an app after an update. A credible workflow must prove **the patch comes from the right source and artifact, resolves the identified vulnerability or security requirement, introduces no security/functional regressions, remains compatible with data and dependent components, supports rollout/recovery, and is actually present in target environments**. Core techniques span **targeted vulnerability verification, positive/negative/bypass tests, unit/integration/E2E, dependency/config reviews, migration rehearsals, performance/resilience testing, canary/blue-green guardrails, runtime digest checks, and post-deploy retests**.

In **SECURITY_SECURITY_ASSURANCE**, conclusions must rest on **traceability from threat/finding → patch change → build/artifact → test run → deployed version → operating evidence → closure or residual risk**. Distinguish **installed vs. effective, merged vs. deployed, mitigated vs. fixed, PASS vs. NOT_RUN/BLOCKED/DEFERRED, and design vs. operating effectiveness**. Any rollback, exception, or emergency test reduction requires clear bounds, accountable owners, and transparent evidence; whenever threats, dependencies, configurations, or architectures change, assurance must be reassessed.
