# Configuration update: Assuring configuration change safety through verification and evidence

## Learning objectives

After this lesson, learners can:

1. Explain **configuration update** within **change assurance**, distinguishing configuration changes from source code changes, configuration baselines, emergency changes, drift, and remediation.
2. Identify the **security impact** of a configuration update across cloud, Kubernetes, IAM, networking, applications, logging, secrets, encryption, backups, and dependent systems.
3. Design a controlled flow: **request → impact assessment → approval → pre-change validation → rollout → runtime verification → monitoring → rollback/fix → evidence**.
4. Build security acceptance criteria and test cases covering functional correctness, **least privilege**, segmentation, telemetry, availability, and recoverability.
5. Apply **Infrastructure as Code (IaC), GitOps, policy as code, signed artifacts, immutable versioning, progressive delivery, and drift detection** in their proper roles.
6. Distinguish **desired state, deployed state, and effective/runtime state**; select evidence proving configuration changed as intended across the **right population**.
7. Organize rollbacks or forward-fixes accounting for **stateful changes, data, keys, certificates, and dependency ordering**, rather than assuming a commit revert suffices.
8. Build an auditable assurance case and findings/remediation report for a production configuration update.

> **Context:** This lesson belongs to the **SECURITY_SECURITY_ASSURANCE** module, focusing on evidence-based evaluation that systems meet security objectives—from risk analysis, security controls, testing, and auditing to remediation and continuous assurance. Policies, timelines, thresholds, and naming conventions in examples are **hypothetical training illustrations**, not automatically mandatory standards for any organization.

## 1. What is a configuration update?

A **configuration update** modifies one or more parameters, rules, bindings, or desired states that determine **how a system operates and enforces controls**. Updates may enter through config files, APIs, cloud consoles, IAM, Kubernetes manifests, secret managers, CI/CD pipelines, or other control mechanisms.

Examples:

- Adding or removing a permission in an IAM policy.
- Modifying a firewall/network security group, API gateway policy, or Kubernetes NetworkPolicy.
- Enabling/disabling an audit source, editing a detection rule, or changing log forwarding paths.
- Adjusting TLS versions, certificate chains, trusted issuers/audiences, or token verification mechanisms.
- Modifying bucket or backup vault retention; swapping a KMS key alias.
- Modifying admission policies, Pod Security settings, or `securityContext`.
- Enabling remote management, debug endpoints, or tracing that may carry sensitive data.
- Changing allowed cloud accounts/regions, SaaS endpoints, or egress routes.
- Updating application config: rate limits, feature flags, retries, timeouts, fail-open/fail-closed behavior.
- Adjusting recovery runbooks, replication, or failover settings.

**A configuration update can alter security posture without changing a single line of application source code.** A new IAM rule or disabled logging setting can expand attack surface even when the application build stays identical.

### 1.1. Distinguishing related concepts

| Concept | Purpose | Example |
|---|---|---|
| **Configuration baseline** | Approved configuration state or requirement set used as an evaluation reference. | Cloud admins require MFA; critical audits must stay enabled. |
| **Configuration update** | Executing an intentional, versioned configuration change. | Routing cloud audits to a new SIEM collector. |
| **Configuration drift** | Actual state diverges from baseline or desired state outside managed changes. | An admin edits a firewall via console after the pipeline deployed. |
| **Change request (CR)** | Record of rationale, scope, risks, and decisions for a change. | CR-2026-081 for migrating the log collector. |
| **Change assurance** | Confirming the change is authorized, controlled, deployed, and operates as approved. | Test results, evidence, and reviewer signoff. |
| **Incident response change** | Urgent adjustment for incident containment/recovery under dedicated governance. | Temporarily blocking a route during containment. |
| **Remediation** | Fixing a finding/vulnerability or control gap. | Adding logging after an audit uncovered a missing source. |
| **Exception** | Bounded decision for cases not yet meeting baseline. | Legacy app temporarily exempted from a TLS rule while monitored. |

An **approved change ticket** does not automatically prove **safe runtime state**. A **merged Git commit** likewise does not prove every workload uses the new configuration.

### 1.2. Why do configuration updates easily cause outages or flaws?

Configurations traverse multiple layers, each with its own source of truth:

- IaC declares intended resources.
- Control planes receive requests and record state.
- Controllers/reconcilers attempt to drive resources to desired state.
- Data planes, processes, or sidecars might not yet have reloaded config.
- IAM evaluation and network routing depend on combined policies and precedence rules.
- Auditing/monitoring might miss events or lack visibility into a region.

Therefore, answer at least three questions:

1. **Intent:** what do we intend to change, and who authorized it?
2. **Effective state:** what is actually being enforced?
3. **Outcome:** did the change achieve expected security and business results within the tested scope?

## 2. Objectives of configuration change assurance

A credible update does more than "succeed" according to a deployment job's exit status. It must protect these objectives:

| Objective | Security question | Potentially required evidence |
|---|---|---|
| **Authorization** | Was the change executed by an authorized actor with proper-level approval? | CR, approval, actor identity, deployment audit. |
| **Integrity** | Did applied content match the reviewed artifact without unauthorized mid-path edits? | Commit/digest, pipeline provenance, signed artifacts where used, effective-state diff. |
| **Least privilege** | Does it avoid granting excessive IAM, network, or workload permissions? | Effective permissions, policy analysis, negative access tests. |
| **Confidentiality/privacy** | Does it avoid opening secret exposure/dump paths or out-of-scope data transfers? | Data-flow diff, egress tests, redaction, secret scans. |
| **Availability** | Does the change avoid disrupting services beyond approved thresholds? | Canary, SLI, error rate, rollback drill. |
| **Observability** | Do logging/detection/alerting keep working during and after rollout? | Canary events, collector health, event-to-alert trace. |
| **Recoverability** | Are rollback/forward-fix and recovery dependencies ready on failure? | Runbooks, backup/config snapshots, restore tests, readiness checks. |
| **Compliance** | Are control requirements and applicable obligations still met? | Criteria mapping, policy-as-code results, legal/compliance review when needed. |
| **Traceability** | Can a reviewer connect requirements, changes, artifacts, and results? | Change ID, test IDs, evidence index, reviewer decision. |

Security assurance must link **risks, requirements, controls, tests, evidence, and remediation**, never treating deployment success as the finish line.

## 3. Threat model for configuration updates

### 3.1. Common risk scenarios

| Scenario | Concrete example | Consequence |
|---|---|---|
| **Unauthorized change** | A principal alters an IAM trust policy outside approval flows. | Privilege escalation, loss of control. |
| **Over-broad scope** | A network rule intended for one subnet applies to the whole VPC. | Exposed services, lateral movement. |
| **Fail-open behavior** | Gateway errors during token validation and lets requests pass. | Authentication/authorization bypass. |
| **Telemetry loss** | Swapping log collectors yet forgetting audit config on one cluster. | Blind spots during incidents. |
| **Secrets exposure** | Placing API keys into ConfigMaps or debug logs. | Credential leaks, elevated unauthorized access risk. |
| **Rollback mismatch** | Reverting app config while DB schemas/keys changed incompatibly. | Corrupted data or lost recoverability. |
| **Supply-chain compromise** | Pipeline applies a manifest different from the reviewed one. | Backdoors or disabled security controls. |
| **Race/ordering** | Revoking old credentials before services receive new ones. | Outage, authentication failures. |
| **Partial rollout** | Only 70% of pods loaded new config; policies diverge. | Indeterminate behavior, bypass, or outage. |
| **Unmanaged drift** | Admin hotfixes via console; Git misses state. | Re-deployment wipes hotfix or preserves vulnerabilities. |
| **Third-party dependency** | Vendor changes endpoints or token scopes affecting local config. | Broken functions, data leaks, shifted obligations. |

Each scenario must link to a **control objective** and **acceptance criteria**. For high-risk changes, writing "risk: low" without specifying attack paths and matching tests is insufficient.

### 3.2. Risk-based change classification

An illustrative model:

| Category | Typical conditions | Minimum assurance |
|---|---|---|
| **Standard / low-risk** | Repeatable, pre-approved procedure, bounded impact, automated checks. | Change trace, policy checks, rollout health, sample audits. |
| **Normal / medium-risk** | Config change with bounded impact on services/controls. | Risk assessment, appropriate approvals, tests, and rollback plan. |
| **High-risk / sensitive** | Touches admin IAM, encryption keys, network trust, log pipelines, production data, or Critical services. | SoD, threat/data-flow review, negative tests, staged rollout, independent verification. |
| **Emergency** | Must change immediately for containment or essential service recovery under permitted workflow. | Minimal scope, logging, authorized approver, post-review, and rollback/review. |

This is an **example policy tiering**. Never classify risk solely because "only one line of YAML changed" or "zero code changed."

## 4. Establishing an auditable change record

### 4.1. Essential fields

| Field | Meaning | Question |
|---|---|---|
| **Change ID** | Links all artifacts and approvals. | Is CR-2026-081 unique? |
| **Business/security reason** | Why change, and which risk is reduced? | Is there a clear finding or objective? |
| **System inventory & scope** | Accounts, clusters, tenants, workloads, regions, versions. | What must change and what must stay untouched? |
| **Before/after state** | Intended configuration delta. | Are there hidden changes via defaults, inheritance, or templates? |
| **Source requirement/control** | Which policy or baseline applies? | Control ID, version, applicability? |
| **Risk scenarios** | Threats, availability, privacy, and dependencies. | What are the fail/bypass paths? |
| **Owner/approver** | Who implements, reviews, and approves? | Were authority and SoD checked? |
| **Test plan** | Static, integration, negative, canary, runtime checks. | Expected vs. actual, pass/fail criteria? |
| **Rollout strategy** | Batches, canary, maintenance, dependencies. | Stop criteria and observation window? |
| **Rollback/forward-fix** | How to recover stateful systems. | Are keys, versions, and permissions ready? |
| **Monitoring** | Metrics, rules, alerts, and owners during rollout. | Will log pipeline failures be detected? |
| **Evidence & findings** | Verification sources, gaps, and retests. | Can someone else reproduce the conclusion? |
| **Closure** | Post-change decision and remaining risk. | Was runtime verified, not just ticket Done? |

### 4.2. Governance manifest example

~~~yaml
change:
  id: "CR-2026-081"
  title: "Route Kubernetes audit events to new collector"
  type: normal-high-impact
  service: order-platform
  environment: production
  owner: platform-observability
  risk_owner: order-service-risk-owner
  target:
    clusters: ["order-prod-a", "order-prod-b"]
    audit_sources: ["kube-apiserver", "cloud-control-plane"]
  reason:
    finding_id: FIND-LOG-022
    objective: "Ensure critical audit events are collected and detected"
  before:
    collector_version: "collector-old"
    pipeline_ref: "pipeline-legacy"
  after:
    collector_version: "collector-new"
    pipeline_ref: "pipeline-v2"
  controls:
    - CTRL-LOG-001
    - CTRL-DET-003
  risk:
    classification: high
    key_scenarios:
      - "Audit events dropped during source transition"
      - "Parser schema change strips actor identity"
      - "New collector lacks network permissions"
  rollout:
    strategy: canary-then-batch
    abort_on: ["critical-log-gap", "collector-unhealthy"]
  validation:
    required_tests: ["LOG-001", "LOG-002", "DET-003", "LOG-004"]
  fallback:
    preferred: "Revert to legacy pipeline while preserving event buffer"
    constraints: "Ensure zero data loss and deduplicate events"
  governance:
    approval_required: true
    security_review_required: true
    independent_post_change_review: true
    status: proposed
~~~

The manifest is an **information structure example**. It does not enable logging by itself, is not a tool standard, and fields like fallback must tie to actual runbooks/tests.

## 5. Distinguishing desired, deployed, and effective state

### 5.1. Three state layers

~~~mermaid
flowchart LR
    P["Policy & approved baseline"] --> D["Desired configuration"]
    D --> C["Build/CI checks"]
    C --> ART["Versioned artifact/digest"]
    ART --> DEP["Deployment controller"]
    DEP --> RUN["Effective/runtime state"]
    RUN --> VAL["Behavioral tests & monitoring"]
    RUN --> DRIFT["Drift detection"]
    DRIFT --> FIX["Reconcile / investigate exception"]
    FIX --> D
    VAL --> E["Evidence & assurance decision"]
~~~

**Desired state:** intended configuration declared in IaC/GitOps/config repositories.

**Deployed state:** control plane, release manager, or orchestrator reports applying a version/artifact.

**Effective state:** what permissions, routing, processes, pods, network/data-plane, and applications **actually enforce at runtime**.

Example:

- Git declares a NetworkPolicy blocking egress.
- Pipeline applies it successfully.
- A wrong namespace/label selector misses the target workload; traffic keeps escaping.
- Therefore, **Git merged and `kubectl apply` success do not prove network segmentation holds**.

### 5.2. What must runtime verification check?

- Resource IDs/namespaces/accounts/regions match the target list.
- Actual config/effective policy matches expected after resolving inheritance and precedence.
- All relevant replicas/nodes loaded the new version.
- No leftover bypasses, legacy endpoints, old webhooks, or over-privileged service accounts remain.
- Controls operate as intended across appropriate positive/negative tests.
- Logs/alerts carry sufficient context and route to the right team.
- Availability, latency, error budgets, and data integrity meet deployment criteria.
- Items lacking visibility are marked **INCONCLUSIVE**, never PASS.

### 5.3. Application configuration has multiple sources

Applications may read values from:

1. Source-code defaults.
2. Config files or chart values.
3. Environment variables.
4. Secret managers/config services.
5. Command-line flags.
6. Runtime feature flags.
7. Dynamic configuration APIs.

**Precedence depends on the application and framework**; never assume a universal rule. Tests must identify the actually effective source rather than reading a file while the process honors an environment variable.

## 6. Pre-change assurance: verifying before deployment

### 6.1. Baseline and inventory

Before updating:

1. Lock the effective **baseline** and version.
2. Lock authoritative inventories of assets, identities, and config endpoints.
3. Capture current-state snapshots/evidence when needed and authorized.
4. Bind control owners, risk owner, and dependencies to the CR.
5. Define the **population** that must change and the population that must stay untouched.
6. List active exceptions and expiration dates.
7. Define minimum telemetry to distinguish success from blind spots.

If inventory is incomplete, a "100%" rollout may mean only 100% of resources visible to the tool.

### 6.2. Security impact analysis

| Domain | Questions to examine before changing |
|---|---|
| **IAM / authentication** | Does it elevate privileges, alter trust, drop MFA, change issuer/audience, or open break-glass paths? |
| **Data flow / privacy** | Does sensitive data flow to new regions/vendors/endpoints? Are purpose and retention still valid? |
| **Network** | Do CIDRs, pod selectors, service mesh policies, DNS, proxies, and egress widen? |
| **Cryptography** | Could key/cert rotation break decryption, recovery, pinned clients, and backups? |
| **Logging / detection** | Could schema, parser, collector, or retention changes drop events/alerts? |
| **Availability** | Could it cause bottlenecks, auth failures, downtime, retry storms, or cascading failures? |
| **Recovery** | Can rollback actually reverse the change? Are there irreversible data migrations or key revocations? |
| **Third party** | Vendor-dependent contracts, subprocessors, new scopes, service status, and migrations? |
| **Governance** | Policy conflicts, expired exceptions, approval authority, or notification requirements? |

### 6.3. Risk analysis and rollout path selection

There is no uniform risk label for "config-only" changes. Evaluate:

- **Severity if misconfigured** and impact scope.
- **Likelihood** driven by complexity, manual steps, privileges, and attack surface.
- **Reversibility** and recovery time.
- **Blast radius** across batches, regions, accounts, tenants.
- **Observability** and time to detect.
- **Change dependencies** across IAM/KMS, network, app, data, and logs.
- **Data migration/compatibility**.
- **Feasibility of safe canary or staged rollout**.
- **Test quality** in pre-production environments.

For changes that cannot safely roll back, prepare **forward-fix, fallback service modes, and data-handling plans** before clicking deploy.

## 7. Approval and separation of duties

### 7.1. Responsibility model

| Role | Responsibility |
|---|---|
| **Requestor** | Proposes update and states business/security rationale. |
| **Configuration/control owner** | Designs desired state, implements change, and maintains control. |
| **Security reviewer** | Evaluates threat/permission/data impact, test contract, evidence, and uncovered risks. |
| **Business/risk owner** | Sets priorities and accepts residual risk **within authority**. |
| **Change authority** | Approves deployment per change management delegation. |
| **Legal/compliance** | Handles external obligations if config changes data, processing, notifications, or SLAs. |
| **Incident/operations** | Executes rollout, monitoring, containment, or rollback as needed. |
| **Independent assurance/audit** | Verifies processes and evidence; assesses findings independently of the config author. |

One person may cover multiple roles in small organizations, yet **conflicts of interest** must be controlled via peer review, protected audit trails, and proper access separation.

### 7.2. Distinct decisions

- **Change approval:** permits deploying a plan within defined scope and conditions.
- **Exception approval:** permits temporary baseline deviation within authority, with expiry and compensating controls.
- **Risk acceptance:** governance decision to manage residual risk; does not change actual control state.
- **Post-change acceptance:** confirms evidence shows the rollout met acceptance criteria, not just deployment permission.

Never assume a single "Approved" signature covers all four decisions.

## 8. IaC, GitOps, and configuration integrity

### 8.1. Benefits of declarative configuration

Infrastructure as Code or GitOps can help:

- Version-control desired state.
- Review diffs via pull requests.
- Tie commits to change IDs, reviewers, and build artifacts.
- Run automated policy/security tests pre-deployment.
- Execute consistent deployments.
- Detect runtime drift against desired state.
- Maintain audit trails and controlled rollback/forward-fix.

However, **GitOps does not replace security review and runtime verification**. Controllers can target the wrong account, manifests can use wrong selectors, or syntactically valid policies can fail intended security goals.

### 8.2. Reviewing a configuration diff

Do not read only added/removed lines. Inspect:

- Semantic impact; did inheritance or defaults change?
- Resource dependencies and which resources will be destroyed/recreated?
- Did wildcards or label selectors expand scope?
- Are secrets referenced securely or embedded directly?
- Did ServiceAccount and IAM permissions expand?
- Do network egress/ingress policies permit extra endpoints?
- Was auditing/retention disabled or reduced?
- Does existing drift cause `apply` to yield unexpected outcomes?
- Are temporary exceptions or protected resources shielded from rollout?
- Does the change depend on an unfinished prior rollout?

A small diff can carry a massive blast radius when modifying a **shared policy** or a default inherited by many workloads.

### 8.3. Policy as Code: pre-deployment checks

Commonly automated rules:

- Deny IAM wildcard grants outside valid exceptions.
- Block public storage for sensitive data.
- Block privileged containers/`hostPath` outside approved cases.
- Enforce baseline-compliant encryption/key policies and logging.
- Block insecure TLS options and production debug endpoints.
- Enforce required tags/owners/regions on resources.
- Block artifacts lacking approved provenance or digests.

**Policy tests are one control layer**; they do not prevent resources from being created outside the pipeline.

### 8.4. Supply-chain assurance for config artifacts

A sample workflow:

~~~text
Change request CR-2026-081
  -> Pull request references CR + security requirements
  -> Review diff by authorized peers
  -> Static syntax/schema validation
  -> Policy-as-code checks
  -> Test plan and acceptance criteria approved
  -> Build immutable config artifact with digest
  -> Deployment identity constrained to target scope
  -> Record deployed digest and effective state
  -> Runtime behavior and source-health tests
  -> Reviewer signoff or finding/remediation
~~~

Where high trust is required, sign artifacts, store provenance, and verify prior to deployment using suitable tooling. Still, **hashes/signatures support integrity and origin only**—they do not prove config content is safe or effective.

## 9. Pre-deployment verification checks

### 9.1. Static validation layer

| Type | Scenario | What it proves and limitations |
|---|---|---|
| **Syntax/schema** | YAML/JSON parsing, required fields, API versions. | Structurally valid artifact; does not prove policy correctness. |
| **Policy as Code** | No public buckets/wildcard rights outside exceptions. | Blocks prohibited states within tested inputs. |
| **Secret scanning** | No hardcoded tokens, passwords, or private keys. | Matches patterns in files; zero hits does not guarantee zero secrets. |
| **Dependency/plan diff** | IaC plan catches resource destroy/replace. | Shows planned delta against current state; plans can go stale. |
| **Config unit tests** | Parsers, schema mappings, defaults, precedence. | Config logic in test fixtures; does not prove production runtime. |
| **Static cross-resource checks** | Network rules, service selectors, IAM references. | Catches broken references; still depends on runtime controller behavior. |

### 9.2. Behavioral validation and negative tests

Behavioral verification should cover:

- **Positive:** legitimate flows keep working.
- **Negative:** unauthorized flows, bad tokens, or prohibited networking are genuinely denied.
- **Boundary:** near rate limits, timeouts, retention windows, or credential expiry.
- **Controlled fault injection:** collector fails, dependency times out, flag errors, worker restarts.
- **Recovery:** rollback/forward-fix and data integrity checks.
- **Observability:** emitted events trace to alerts/cases and on-call.
- **Compatibility:** old/new clients, replicas, and dependency versions.

Testing only positive paths can overlook **security bypasses**.

### 9.3. Explicit PASS criteria

Never write "tests pass" without defining what was verified.

A test case should specify:

~~~yaml
test_id: "SEC-IAM-NEG-001"
change_id: "CR-2026-081"
scope: "order-api production-like integration environment"
objective: "Prevent non-admins from calling privileged endpoints"
preconditions:
  - "Auth policy v3 deployed"
  - "Test identity cannot hold admin permission"
action: "Invoke test-only privileged operation"
expected:
  http_status: 403
  audit_event_present: true
  no_state_change: true
evidence:
  - "Identity and effective claims snapshot"
  - "Request/response and backend state verification"
  - "Raw audit event with correlation ID"
result: "NOT_RUN"
~~~

This is an **illustrative test fixture**, not a method to probe live production unapproved. Execute tests only against authorized accounts, endpoints, and data.

## 10. Progressive rollout, canary, and blast radius

### 10.1. Why phase rollouts in batches?

A bad config can impact every request in seconds. Phased rollout limits fault scope, provided:

- Canary truly represents the business flows and security controls needing testing.
- Observation lasts long enough, including delayed behaviors.
- Resources and dependencies are isolated so faults do not spread system-wide.
- Stop conditions and rollback paths remain functional.

### 10.2. Common strategies

| Strategy | Description | Specific risks |
|---|---|---|
| **All-at-once** | Update everything in one wave. | Large blast radius; suits simple, well-verified, bounded-risk changes. |
| **Rolling update** | Replace replicas/nodes gradually. | Old and new versions coexist, risking policy/schema mismatches. |
| **Canary** | Apply to a small slice first, verify, then expand. | Canary fails to represent sensitive traffic/tenants/regions. |
| **Blue/green** | Two environments or config sets; switch traffic once ready. | State/data or shared IAM/KMS may not isolate cleanly. |
| **Feature-flag rollout** | Enable conditional logic per user cohort. | Flag service availability, authz precedence, and targeting bugs. |
| **Region/account sequencing** | Update one fault domain at a time. | Shared dependencies propagate impact across regions. |
| **Shadow/dual-write (where suitable)** | Send copies to new path to verify before switching. | Risks duplicate data or purpose/retention violations; must be controlled. |

No rollout strategy guarantees safety if **validation and fallback fail to fit the scenario**.

### 10.3. Gating and stop criteria

Example: a high-risk rollout advances to the next batch only if:

1. Desired digest appears on exact targets with zero unexpected configs.
2. Functional SLIs stay within approved bounds.
3. Authentication and authorization negative tests pass.
4. Logging source health and critical detection use cases still produce evidence.
5. No abnormal spikes in outbound traffic or sensitive data egress.
6. Zero unresolved change-induced High-severity findings.
7. On-call and rollback owner confirm readiness.

**Metrics looking fine for a few minutes do not prove** safety against rare threats or delayed effects. Specific tests and an adequate observation window are needed.

## 11. Rollback is not always a commit revert

### 11.1. Reversible vs. non-reversible changes

Easily reversed config updates:

- Feature flags affecting no persistent data.
- Routing shifts between protocol- and state-compatible backends.
- Well-tested rate-limit threshold adjustments.

Changes **that cannot be reversed by a simple Git revert**:

- Revoking or rotating encryption keys rendering old data unreadable unless decrypt paths remain.
- Altering database schemas or migrating data into new formats.
- Changing DNS/issuer/audience, invalidating old client tokens and requiring coordination.
- Deleting or overwriting logs, object versions, snapshots, or backups.
- Shortening retention, permanently purging data beyond recovery.
- Shifting data residency/third-party endpoints after data has already moved externally.

### 11.2. Minimum rollback runbook

- **Trigger:** which thresholds force stop/cancel/revert?
- **Decision owner:** who holds decision authority and who executes?
- **Previous artifact:** digest/version of prior config and dependencies.
- **Data compatibility:** can the old app version read current data/state?
- **Credentials/keys:** are keys, certificates, and permissions still valid to go back?
- **Rollback ordering:** exact sequence across network, IAM, services, schemas, and DNS.
- **Rollback time objective:** acceptable duration per business impact.
- **Validation:** functional, security, data integrity, logging, and traffic post-rollback.
- **Evidence:** timestamps, commands/runbook steps, decisions, outcomes, and impact.
- **Follow-up:** root cause, new change ID if needed, and re-verification of controls.

**Staging rollback tests** help yet must note production differences. For High/Critical changes lacking safe rollback, prepare a **forward-fix plan and stop conditions** before starting.

### 11.3. Secure rollback does not mean restoring vulnerable config

If the old config held a severe vulnerability, full rollback reopens the flaw. Decide by weighing **both risks simultaneously**:

1. Outage/data corruption risk from the new change.
2. Exploitation risk from reverting to the old version.

Select degraded mode, isolation, emergency rules, or approved forward-fix rather than defaulting to revert. Record this in the change decision and post-change risk record.

## 12. Change assurance for IAM and permissions

### 12.1. IAM involves inheritance and effective permissions

An IAM edit can behave very differently from what the policy file suggests:

- Permissions inherited via groups and nested roles.
- Trust policies and delegated administration.
- Service principals capable of assuming roles.
- Organization policies/SCPs or permissions boundaries.
- Resource policies combined with identity policies.
- Session policies and token claims.
- Kubernetes RBAC/cluster roles, admission, and workload identity.
- Caches or sessions issued prior to the change.

To conclude least privilege still holds, evaluate **effective permissions**, not a single JSON policy.

### 12.2. Critical tests

| Test | Expected |
|---|---|
| Identity needing new rights executes exact allowed operation. | Succeeds within exact scope. |
| Out-of-scope identity calls the same operation. | Denied, with appropriate audit log. |
| Authorized identity targets out-of-scope resource. | Denied. |
| Revoked old service principal/role. | No longer holds out-of-policy access; watch active session/token lifetimes. |
| Unauthorized actor attempts to edit IAM policy. | Denied or detected and handled per control objective. |
| Key/credential rotation. | Old rights revoked per lifecycle; valid apps stay up without ordering outages. |

Never count a test as passing solely because the API returned an error code; confirm rejection stems from **authorization** and zero unintended backend side effects occurred.

## 13. Change assurance for Kubernetes

### 13.1. High-impact configurations

- Pod Security admission/namespace labels.
- Security context: privileged, root user, Linux capabilities, seccomp, read-only filesystem.
- ServiceAccount, RBAC, workload identity, and token automounting.
- Admission webhooks and policies, including fail-open/fail-closed behavior.
- NetworkPolicies, service mesh policies, ingress, egress, DNS.
- ConfigMaps/Secrets, image pulls, digests, and registry trust.
- Resource limits, readiness/liveness probes, rollout strategies.
- Kubernetes API auditing, node/container logging, and telemetry.
- Storage classes, backups, and persistent volume snapshots.

### 13.2. Example Kubernetes Deployment updating securityContext

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: orders
spec:
  replicas: 3
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
    spec:
      automountServiceAccountToken: false
      containers:
        - name: order-api
          image: registry.example.invalid/order-api@sha256:REPLACE_WITH_VALID_DIGEST
          securityContext:
            allowPrivilegeEscalation: false
            runAsNonRoot: true
            capabilities:
              drop: ["ALL"]
            seccompProfile:
              type: RuntimeDefault
          ports:
            - containerPort: 8080
~~~

This is an **illustrative snippet, not a deployment-ready manifest**: supply a valid image digest, confirm the image runs non-root, and configure app/probes, resources, traffic, policies, and secrets per environment. Setting `automountServiceAccountToken: false` breaks apps needing the Kubernetes API. A proper security update **evaluates these dependencies beforehand**, rather than flipping parameters and celebrating crashing pods.

### 13.3. Post-change checks

1. Actual `PodSpec` across **every replica** in the Deployment carries expected fields.
2. Workload runs under expected user and filesystem permissions.
3. No unintended privilege escalation or Linux capabilities remain.
4. No ServiceAccount token is mounted outside approved conditions.
5. Old/new replicas during rolling updates do not create temporary exposure beyond thresholds.
6. Readiness, latency, app errors, and error budgets meet criteria.
7. Auditing/monitoring still receive security events.
8. Fallback to an appropriate version exists if the image requires new rights and fails to run.

**A manifest specifying `securityContext` does not prove full runtime enforcement**, especially if the workload accesses privileged dependencies elsewhere.

## 14. Change assurance for logging and detection

### 14.1. Changes requiring scrutiny

- Changing audit sources or log destinations.
- Editing parsers, field schemas, and actor/target mappings.
- Editing filters/sampling that risk dropping critical events.
- Changing retention, access controls, encryption, and log integrity.
- Editing detection rules, thresholds, suppressions, or allowlists.
- Changing alert routing/on-call schedules.
- Migrating SIEMs, regions, or log-processing vendors.

### 14.2. Coverage argument pattern

**Claim:** "Post-update, Critical audit sources in scope continue sending mandatory events and privilege-escalation detection use cases remain operational."

Requires:

- Inventory of Critical sources independent of connectors self-reporting healthy.
- Before/after config diffs and collector/parser versions.
- Evidence of raw source events, ingestion, indexing, and searchability.
- Authorized privilege-escalation test events or high-fidelity synthetic fixtures.
- Event-to-alert-to-case timeline with accurate actor/target.
- Negative tests preventing false alerts on legitimate operations.
- Source-health alert for stopped collectors.
- Reconciliation of missing events, duplicates, clock skew, and rollout backlogs.
- Limitations: untested event types or clusters.

### 14.3. Timestamp example

A test emits an event at **10:00:00 UTC**, collector ingests at **10:00:12**, rule fires at **10:00:25**, and case reaches on-call at **10:00:40**. If internal objective is **60 seconds from event to delivered**, this test passes within tested fixtures and pipeline path.

However, testing one cluster does not prove **all clusters pass**. Record **denominators**, source coverage, and continuous health monitoring throughout transition.

## 15. Change assurance for cryptography, secrets, and data

### 15.1. TLS/certificate updates

Verify:

- Server-side protocols and cipher suites per policy.
- Certificate chains, SANs, expiry, revocation handling, and trust anchors.
- Compatibility with old/new clients.
- No weak ports/endpoints left reachable via alternate paths.
- Live runtime handshakes from authorized client paths.
- TLS error logs and recovery capability if the new certificate fails.

**Uploading a new certificate does not mean every replica/proxy is serving it.**

### 15.2. Key and secret rotation

A rotation may follow:

1. Generate or stage the new key/secret in an appropriately permissioned vault.
2. Grant decrypt/verify or token-acceptance rights in safe operational order.
3. Cut services over to the new credential and verify live usage.
4. Restrict and revoke the old credential while accounting for active sessions, retries, and offline jobs.
5. Verify auditing and ensure secrets never appear in logs/config artifacts.
6. Ensure backups, DR, and historical data remain accessible per policy.
7. Record evidence of rotation, revocation, and any un-updated consumers.

Never "rotate" by **printing the new secret into CI logs** or deleting old keys before verifying decryption of retained data.

### 15.3. Retention/data residency configs

Shortening retention from 180 days to 30 days may or may not be acceptable depending on requirement sources. Prior to applying:

- Legal/compliance identifies contracts/regulations and legal holds.
- Data owner identifies datasets, copies, backups, and subprocessors.
- Security assesses audit/incident evidence needing preservation.
- Platform inspects lifecycle policies and targeted objects.
- Run simulation/dry-run if supported by the platform.
- Confirm **irreversible impact** once data is purged.
- Measure/test post-update state and govern justified exceptions.

This shows why a **configuration update can be a major business and legal change**, not merely an infrastructure tweak.

## 16. Assurance case: why is this change safe?

### 16.1. Claim–Argument–Evidence

~~~mermaid
flowchart TD
    TOP["G0: Update C meets security objectives in scope"]
    S["S0: Argument across authorization, correctness, operation, recovery"]
    G1["G1: Change has proper approval and risk review"]
    G2["G2: Artifact reviewed, tested, and applied to exact targets"]
    G3["G3: Effective configuration meets baseline and security tests"]
    G4["G4: Monitoring and logging retain full coverage"]
    G5["G5: Recovery/rollback or forward-fix prepared and verified"]
    E1["CR + DoA + review + policy mapping"]
    E2["Diff + digest + deployed/effective state"]
    E3["Negative tests + functional canary"]
    E4["Source health + event/alert/case trace"]
    E5["Recovery plan + tests + decision log"]
    TOP --> S
    S --> G1
    S --> G2
    S --> G3
    S --> G4
    S --> G5
    G1 --> E1
    G2 --> E2
    G3 --> E3
    G4 --> E4
    G5 --> E5
~~~

**Warrant:** if targets are completely identified, the update is authorized, artifacts and effective states match, security behavior passes within test scope, and observability plus failure recovery are sufficient, there is grounds to conclude the update meets evaluated objectives in scope. It cannot be extrapolated that the entire system is immune to every threat scenario.

### 16.2. Critical defeaters

- An account/cluster was missing from the deployment target inventory.
- An operator holds direct config edit rights outside GitOps.
- Policy precedence lets an older rule override the new rule.
- A pod/node failed to reload config despite controller reporting success.
- Negative access tests used one role while another admin role bypasses it.
- Monitoring shares the exact pipeline being updated, blinding self-detection on failure.
- Rollback artifact requires a KMS key that was deleted.
- Contract/vendor changes push data flows beyond approved scope.
- An expired exception was still applied to the release.
- Unit tests ran against defaults differing from production.

When a material defeater remains unaddressed, conclude **PARTIAL or INCONCLUSIVE** instead of PASS.

## 17. Case study: migrating the Kubernetes audit collector for Order Platform

### 17.1. Context and objectives

Order Platform runs two production clusters:

- **order-prod-a**: runs checkout and order workers.
- **order-prod-b**: runs batch and admin jobs plus reporting.

The organization wants to switch from an old collector to a new collector for better stability. Hypothetical security requirement: **all Kubernetes API audit events in the privileged-changes category must be recorded and generate detections/alerts across production clusters**.

An update can fail in subtle ways: auditing works only on cluster A, the new parser drops the username field, backlogs delay alerts, or network rules block collector egress.

### 17.2. Risk analysis

| Risk ID | Scenario | Control/solution | Test |
|---|---|---|---|
| R-LOG-01 | Audit source lost on one cluster. | Source inventory, coverage health, canary. | T01 inventory reconcile, T02 per-cluster canary. |
| R-LOG-02 | New parser drops actor/target. | Schema contract, parser regression. | T03 field mapping and unknown-field tests. |
| R-LOG-03 | Collector delivers yet misses detection. | Pipeline/lookup, correlation tests. | T04 raw-to-alert-to-case. |
| R-LOG-04 | Rollout causes duplicate or dropped events. | Bounded buffers, dedup, reconciliation. | T05 consistency and backlog tests. |
| R-LOG-05 | Over-broad SIEM creds or leaked secrets. | Scoped identity, vault, rotation, log redaction. | T06 negative permission/secret exposure. |
| R-LOG-06 | Rollback loses access to legacy pipeline. | Maintain controlled fallback until validated. | T07 rollback drill. |

### 17.3. Rollout phases

**Phase 0 — pre-deploy**

- Lock inventory of both clusters, audit source IDs, accounts, and timezones.
- Save baseline configs, parsers, rules, source/target permissions, and evidence of source health.
- Review CR, approvals, threat scenarios, rollback/runbook.
- Test with synthetic audit events in a lab or representative integration environment.
- Define abort conditions before canary.

**Phase 1 — canary**

- Apply the new collector to one controlled source.
- Keep an appropriate independent observation channel to catch collector failures.
- Emit authorized privileged-change event fixtures.
- Verify actor/target, event time, ingest, alert, and case.
- Assess backlog, error rates, CPU/memory, and data permissions.
- If any critical test fails, **halt rollout expansion**.

**Phase 2 — cluster-by-cluster expansion**

- Roll out to `order-prod-a`, then `order-prod-b` in approved order.
- Capture dedicated evidence per cluster; never extrapolate cluster A results to B.
- Verify 100% of Critical audit sources and mandatory event classes.
- Monitor ingress/egress, token scopes, collector drift, and lag.
- Log runtime edits and any deviations.

**Phase 3 — post-deploy**

- Reconcile event counts and source coverage across the cutover period.
- Execute detection regression and alert delivery tests.
- Confirm no unauthorized permissions or secrets linger on old/new paths.
- Run fallback test if practical evidence is insufficient.
- Review incidents/tickets and decide whether to close CR or open remediation.

### 17.4. Test and evidence matrix

| Test ID | Target to meet | Method | Evidence |
|---|---|---|---|
| **T01 Population** | Both clusters and all Critical audit sources inventoried/reconciled. | Compare API resources, logging baseline, source register. | Inventory snapshot, query/version, scope approval. |
| **T02 Event generation** | Sample events from each cluster appear at source and pipeline. | Authorized canary or permitted audit test. | Raw event IDs, source timestamps, ingest refs. |
| **T03 Schema** | Actor, verb, target, outcome preserved accurately. | Parser regression fixtures and raw/normalized review. | Before/after schema, fixture outputs. |
| **T04 Detection** | Priority security use case triggers alert on right route. | Positive/negative rule tests, case inspection. | Rule version, event-to-alert-to-case timeline. |
| **T05 Consistency** | Zero missing critical events during rollout or handled per approved rules. | Reconcile counts, duplicates, lag, and buffer health. | Metrics, error logs, reconciliation record. |
| **T06 Least privilege** | Collector accesses only needed sources/destinations. | Effective IAM review, denied access tests. | IAM config, negative tests, audits. |
| **T07 Fallback** | Can revert to old path within bounds without exceeding loss limits. | Authorized rollback rehearsal, queue consistency checks. | Runbook, timestamps, event reconciliation. |
| **T08 Post-change health** | Source coverage and collector health stay stable across window. | Continuous monitoring and fail-source alerts. | Health trends, alerts, owner acknowledgements. |

### 17.5. Example outcome

Suppose:

- `order-prod-a`: T01–T08 pass within scope.
- `order-prod-b`: collector deployed yet parser dropped the **actor.id** field for one audit event class.
- T04 for one technique on cluster B failed to fire an alert because the rule needed `actor.id`.
- T05 revealed a 12-minute ingestion window with uncertain completeness.

**Do not close CR as PASS simply because both deployment jobs succeeded.**

Handling:

1. **Block rollout/closure**; evaluate reverting to known-good parser/collector or controlled forward-fix.
2. Preserve raw evidence of missing `actor.id`, missed rule, and 12-minute gap.
3. Assess detection impact for activity occurring during that window.
4. Open findings for schema/detection and source completeness; assign owners and severity.
5. Fix parser, run negative/positive tests, reconcile source-to-alert end-to-end.
6. Update conclusion per scope and new period without erasing the historical gap.

### 17.6. Claim after retest

> Within the scope of the two inventoried production clusters and following the parser fix, tested privileged audit events were generated, ingested, and triggered alerts/cases per approved criteria. The November assessment has an explicit 12-minute visibility gap, and the conclusion does not generalize to untested event types.

This statement is **measured and auditable**, unlike "logging is 100% secure."

## 18. Second example: updating IAM permissions for an integration

### 18.1. Context

An analytics SaaS needs purchase events. A requester asks to broaden IAM permissions from send-only events to **reading all customer records** to "simplify integration." This exceeds data-processing purpose and widens blast radius if tokens leak.

**Risk:** excessive permissions, unauthorized data access, vendor data leakage, difficult revocation at offboarding.

### 18.2. Assessment and redesign

- Identify exact required fields: event ID, timestamp, order status, data classification.
- Separate **send-only events** from **read-all customer data**.
- Design a proxy/schema allowlist to minimize data instead of granting broad permissions.
- Define principals, token lifetimes, secret storage, and regions/tenants.
- Review contract/subprocessor and privacy implications.
- Test that out-of-scope API calls are denied and logged.
- Test rotation/revocation and event-pipeline compatibility.
- Implement egress rollback/disablement and anomaly alerts.

### 18.3. Acceptance criteria

| Claim | Expected | Evidence |
|---|---|---|
| API principal holds only purpose-bound scopes. | Effective permissions deny read-all customer access. | IAM snapshot, policy evaluator, and denied call. |
| Payload contains only approved fields. | Extra PII never leaves proxy. | Schema allowlist, synthetic output, DLP review. |
| Tokens are never logged or committed. | Absent from build/log artifacts. | Secret scans, config reviews, restricted-access evidence. |
| Checkout stays up when vendor fails. | Queues/circuit breakers and degradation tests work. | Functional fault injection, retry/backlog metrics. |
| Clean offboarding works. | Revocation and data-flow cutoff tested. | Revoke tests, blocked requests, inventory. |

The **risk owner** must not approve out-of-scope privilege creep merely to hit an integration schedule, especially if contracts or privacy rules forbid it.

## 19. Emergency configuration updates

During incident response, full normal-change workflows may be too slow. Still, **pre-defined emergency governance** is essential.

### 19.1. Minimum requirements

1. Genuine emergency trigger and authorized decision maker.
2. Narrowest scope, shortest duration, exact commands/configs recorded.
3. Second reviewer or audited concurrent approval where feasible.
4. Protect logs and evidence, especially when modifying telemetry sources.
5. Maintain revert/containment plans so no permanent backdoor remains.
6. Monitor security/availability throughout the change.
7. Post-review within policy timeframe covering root cause, residual risk, and findings.
8. Return to normal baseline or establish a time-bound exception via proper workflow.
9. Never use the "emergency" label to bypass legal/contractual obligations.

### 19.2. Example

Incident with suspected exposure of a service credential. Operations must revoke the token and issue a new credential:

- Record credential ID, actor, timestamp, and revocation method.
- Verify every consumer receives the new credential in proper sequence.
- Immediately block old credentials on critical paths.
- Check delayed jobs, active sessions, and traffic using the old credential.
- Protect the audit trail and trace requests before and after.
- Post-review the secret lifecycle and verify whether the pipeline exposed it.

**Never place secret values into evidence packages or tickets**. Record only IDs, metadata, and proof of revocation under appropriate access controls.

## 20. Post-change findings, exceptions, and remediation

### 20.1. Result classifications

| Result | Meaning | Required action |
|---|---|---|
| **PASS within scope** | Control has sufficient evidence per acceptance criteria, targets, and period. | Archive record and monitor. |
| **FAIL** | Valid evidence shows criterion unmet. | Stop/escalate, finding, rollback/fix, retest. |
| **PARTIAL** | Some targets/cases pass; others fall short. | State exact scope, address remaining items. |
| **INCONCLUSIVE** | Insufficient evidence on population, effectiveness, sources, or tests. | Gather more data; never treat as PASS. |
| **NOT_APPLICABLE** | Criterion justifiably inapplicable with proper approval. | Record rationale and review triggers. |
| **APPROVED_EXCEPTION** | Gap governed via time-bound authorized decision. | Track conditions/expiry; **never flips control FAIL to PASS**. |

A change can **deploy successfully yet fail assurance**. Systems must track technical deployment status and security verdicts separately.

### 20.2. Sample finding record

~~~yaml
finding_id: CHG-2026-047
change_id: CR-2026-081
control_id: CTRL-DET-003
asset: "order-prod-b"
criterion: "Privileged API audit events must retain actor identity"
condition:
  observed: "Parser mapping drops actor.id for event type X"
  first_seen_utc: "2026-11-28T10:00:00Z"
  assessment_period: "2026-11-28 rollout window"
evidence:
  - EV-RAW-AUDIT-018
  - EV-PARSER-DIFF-004
  - EV-ALERT-NEGATIVE-007
status: OPEN
risk:
  scenario: "Privilege changes may not be detected/attributed"
  severity: high
root_cause:
  status: investigating
owner: detection-platform
remediation:
  action: "Correct parser and validate raw-to-alert mapping"
  acceptance: "Actor field retained; positive/negative tests pass"
  due_at: "2026-12-02T00:00:00Z"
retest:
  result: pending
  reviewer: security-assurance
~~~

This is **hypothetical data**. Never close a finding solely because parser code merged; verify effective state, alert behavior, and assess the data-gap window where feasible.

## 21. Configuration update evidence package

### 21.1. Suggested layout

~~~text
security-assurance/change/CR-2026-081/
  request-and-impact.md
  control-requirements-and-policy-versions.md
  architecture-and-dependency-map.md
  authority-approvals.md
  change-diff-and-artifact-digest.txt
  rollout-plan-and-abort-criteria.md
  baseline/
    effective-state-before.json
    source-health-before.json
  validation/
    static-and-policy-as-code-results.json
    positive-negative-test-results.json
    canary-and-rollout-timeline.csv
    effective-state-after.json
    source-health-and-alert-test.json
  recovery/
    rollback-or-forward-fix-runbook.md
    authorized-rollback-test.json
  risk-and-findings/
    issues-and-exceptions.csv
    remediation-and-retest.json
  assurance/
    claim-argument-evidence.md
    evidence-index.csv
    reviewer-verdict-and-limitations.md
~~~

Layout is illustrative; creating these exact files is not mandatory. Evidence may live across GRC, CI/CD, SIEM, and ticketing systems with proper **access controls and retention**.

### 21.2. Critical metadata

An evidence record should capture:

- Change ID, asset/control/test IDs, and assessment run.
- Source, collector, query/tool/parser, and versions.
- Commit SHA/config digest or artifact identity.
- UTC timestamps, scope, tenant/account/cluster/region.
- Expected, actual, pass/fail/inconclusive, and assessor.
- Raw-to-derived transformations, completeness, sampling, and timezone.
- Evidence classification, access control, and provenance/integrity.
- Links to findings, exceptions, reviewer decisions, and retests.

A log file with a valid hash **does not prove log sources were complete**. A post-rollout screenshot **does not prove continuous compliance across the entire period**. Evidence must match the claim type.

## 22. Metrics for the change assurance program

| KPI | Illustrative definition | Pitfalls to avoid |
|---|---|---|
| **Changes with approved risk review** | In-scope changes with valid risk review and approval / total required changes. | Counting under-authorized approvals as met. |
| **Pre-change validation coverage** | Changes with complete test/policy results per risk tier / total needing checks. | Counting pipeline success despite skipped tests. |
| **Effective-state verification rate** | Targets verified for accurate effective config / total applicable targets. | Using deployment success as numerator. |
| **Security regression rate** | Changes causing security criterion failures / changes with complete evaluation. | Dropping unknowns from denominator to artificially lower rate. |
| **Drift detection latency** | Time from drift onset to actionable detection. | Ignoring source health and missing telemetry. |
| **Rollback/forward-fix success** | Change failures achieving verified recovery within objective. | Measuring only commit revert, ignoring data integrity. |
| **Critical change evidence completeness** | Share of high-risk changes with approved diff, tests, runtime evidence, verdict. | Abundant files mismatched to scope. |
| **Change-induced incidents** | Incidents causally linked to changes where verifiable. | Inferring causation from timestamp proximity alone. |
| **Exception aging** | Baseline-deviating config exceptions overdue or repeatedly renewed. | Counting exception approval as control pass. |
| **Mean time to remediate failed changes** | Time from confirmed failure to retest closure. | Closing tickets without testing. |
| **Out-of-band changes** | Changes outside approved workflows detected in period. | Seeing 0 events due to broken logging and reporting zero. |
| **Source-health coverage** | Share of monitoring sources adequately observing changes/detections. | Treating "no alerts" as healthy. |

### 22.1. Do not turn metrics into targets

If teams are judged solely on "100% change success," they may:

- Mark success before post-change tests run.
- Hide risky changes to avoid approvals.
- Label difficult assets "out of scope."
- Use non-expiring exceptions.
- Conceal rollbacks and deployment failures.
- Cut negative tests to boost PASS rates.

A mature program discloses **gaps, unknowns, rollbacks, findings, and residual risk** alongside success rates.

## 23. Practical exercise

An operations team plans to modify API gateway configuration for a Critical payment service:

- Switch JWT issuer to a new IdP.
- Enable new public key/JWKS caching behavior.
- Update accepted token audiences.
- Restrict access to admin APIs.
- Raise rate limits for peak load.
- Modify log field mappings and alert rules.
- Roll out across 3 regions.

In staging, all functional tests pass. In canary region A, an old service account still calls admin endpoints via the old audience; region B fails to ingest logs for one token rejection type; region C has not deployed yet.

**Tasks:**

1. Write a change request with objective, scope, dependencies, approvals, and risk classification.
2. Identify at least five threat scenarios covering auth bypass, excessive privileges, token validation failures, log gaps, and rate-limit impacts.
3. Distinguish desired, deployed, and effective states across all three regions.
4. Propose negative tests for issuer, audience, expired tokens, signature/key rotation, admin authorization, and direct bypasses.
5. Why do passing functional tests not permit concluding security acceptance?
6. Build a population table across the 3 regions showing PASS/FAIL/NOT_DEPLOYED per criterion.
7. Explain why missing log sources in B are INCONCLUSIVE or FAIL depending on criteria, never "zero token rejections."
8. Propose abort criteria and rollback/forward-fix options if the new IdP proves incompatible.
9. List evidence to archive from CI, deployment, runtime, IdP, API gateway, and alerts/cases.
10. Identify who holds authority to approve the change and accept residual risk for a Critical service.
11. Write a finding for the still-accepted old audience, including unverified root cause, owner, deadline, and retest.
12. Post-fix, design a post-change assurance argument proving token validation paths are enforced within scope.

### 23.1. Assessment hints

- **Region A:** evidence shows an admin endpoint path accepts a disallowed audience; this is **FAIL** for that criterion if policy forbids it.
- **Region B:** mandatory audit events are missing; if faulty source mapping is proven, mark **FAIL**; if evidence cannot establish whether events were generated/ingested, mark **INCONCLUSIVE** with an explicit gap.
- **Region C:** un-deployed; cannot count as post-change PASS.
- **Top claim:** "The new configuration is safely deployed across all three regions" **is not supported**.
- **Action:** halt expansion, investigate audience validation and logging pipelines, fix and retest, then reassess the decision within scope.

## 24. Configuration update assurance checklist

- [ ] Change has ID, owner, business/security rationale, and requirement sources.
- [ ] System boundary, asset inventory, population, environments, regions, and period locked.
- [ ] Before/after configs and dependencies versioned with appropriate digests/references.
- [ ] Threat/data-flow/IAM/network/crypto/logging/DR impacts assessed.
- [ ] Risk tier, risk owner, approval authority, and SoD verified.
- [ ] Legal/compliance/vendor obligations reviewed where scope touches them.
- [ ] Clear acceptance criteria exist for security, functionality, availability, data integrity, and observability.
- [ ] Pre-change syntax/schema, static checks, secret scans, IaC plans, and policy tests applied per risk.
- [ ] Test plan covers positive, negative, boundary, failure, and recovery scenarios appropriately.
- [ ] IaC/GitOps diffs reviewed for semantics, defaults, selectors, and inheritance.
- [ ] Artifact provenance and deployment identities trace back to approvals.
- [ ] Rollout scoped to blast radius; canary/stages have stop criteria.
- [ ] Desired, deployed, and effective states distinguished across all targets.
- [ ] Runtime verification checks effective permissions, routes, security controls, and app behavior.
- [ ] Monitoring/alerting/source health maintain full coverage before, during, and after rollout.
- [ ] Rollback/forward-fix plans address keys, secrets, schemas, data, and dependencies.
- [ ] Git revert is not treated as sufficient recovery for irreversible changes.
- [ ] Approved exceptions are never used as evidence of a passing control.
- [ ] Evidence carries source, timestamp, version, target, result, provenance, and limitations.
- [ ] FAIL/PARTIAL/INCONCLUSIVE kept separate rather than rolled into success.
- [ ] Findings/remediation owners and retests assigned upon deviations.
- [ ] Change closes only after post-change verification and reviewer decision.
- [ ] Continuous drift detection and reassessment triggers established.
- [ ] Metrics/reporting disclose security coverage, data quality, and remaining risk.

## 25. Self-assessment questions

1. Why can a one-line YAML change still be classified as high-risk?
2. How do desired state, deployed state, and effective state differ?
3. What configuration risk types can a passing CI job miss?
4. Why reconcile asset/cluster/account inventories independently against deployment targets?
5. When is a negative authorization test more valuable than an IAM policy screenshot?
6. Does a Kubernetes manifest setting `securityContext` prove the workload runs with intended privileges?
7. Which assumptions break when relying on Git revert to roll back key rotation or database migration?
8. When swapping log collectors, which test proves actor/target fields survive parsing?
9. Why does a passing canary in one tenant not prove every tenant shares identical configs and data flows?
10. Can an approved exception flip a failing control to PASS?
11. When an external vendor changes data processing regions, what extra items must change assurance review?
12. How can a network rule edit inflate blast radius through label selectors or policy precedence?
13. What evidence proves a log pipeline stayed healthy throughout rollout, not just afterward?
14. When must forward-fix be chosen over rollback?
15. How do risk owner, change authority, security reviewer, and control owner roles differ?
16. Design a test catching out-of-scope IAM privilege expansion after an update.
17. If three cloud regions deploy unevenly, what is the most honest reporting format?
18. Draft a finding for config drift outside GitOps and define closure acceptance criteria.
19. Write an assurance claim with scope, 4–5 subclaims, and matching evidence for a realistic config change.
20. Propose a dashboard showing effective-state verification, security regressions, unknowns, remediation, and source health.

**Key takeaway:** **A configuration update is never safe merely because it was approved, merged, or deployed cleanly.** Security assurance must prove the configuration changed **from authorized requests, on the exact targets, with accurate privileges, tested under risk scenarios, evidenced at runtime, preserving telemetry, and backed by failure recovery**. Recording every change, gap, exception, finding, and retest builds **continuous change assurance** across development and operations.
