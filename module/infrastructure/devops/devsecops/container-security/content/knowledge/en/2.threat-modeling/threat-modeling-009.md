# Turning Threat Models into Security Requirements and Verification

## Learning Objectives and Context

Within the **Threat Modeling** chapter of `DEVSECOPS_CONTAINER_SECURITY`, drawing data flow diagrams, spotting entry points, and listing attack scenarios is only half the job. Real value emerges when the team translates those findings into **clear security requirements with accountable owners, acceptance criteria, and verified evidence**.

This module addresses container security end-to-end across **build → image distribution → deployment → workload execution → monitoring and response**, spanning image design, vulnerability scanning, SBOMs, registry protection, Linux privilege limits, secrets, Pod/Kubernetes policies, and runtime monitoring. This lesson connects those domains into a decision loop actionable across backlogs, CI/CD, release workflows, and operations.

After completing this lesson, learners will be able to:

1. Translate a threat model finding into a **specific, testable, risk-linked** security requirement.
2. Distinguish **threat scenarios**, **control objectives**, **requirements**, **implementations**, **acceptance criteria**, and **evidence**.
3. Build a traceability matrix linking assets and threat scenarios to owners, controls, tests, outcomes, and remediation status.
4. Design positive and negative tests covering images, registries, pipelines, Pods, Kubernetes RBAC, networking, secrets, and runtime monitoring.
5. Embed verification into appropriate SDLC gates, handle failures and time-bound exceptions, and update threat models when architecture changes.

**Core idea:** saying “improve container security” is insufficient for engineers to implement or QA to verify. You must state **who must block which action, under which conditions, using which mechanism, and how to prove the mechanism is actually enforced**.

## 1. From Findings to Evidence: A Traceable Chain

A threat model captures actors, entry points, trust boundaries, assets, exploit preconditions, and consequences. Yet a list of threats changes zero real-world configurations by itself. Teams must turn prioritized threats into engineering tasks and verified outcomes.

```mermaid
flowchart TD
    A[Assets and trust boundaries] --> B[Threat scenario with ID]
    B --> C[Risk assessment and prioritization]
    C --> D[Control objective]
    D --> E[Measurable security requirement]
    E --> F[Design / config / process]
    E --> G[Acceptance criteria and tests]
    F --> H[Enforcement at build / deploy / runtime]
    G --> I[Verification evidence]
    H --> I
    I --> J{Objective met?}
    J -->|Met| K[Close requirement conditionally and monitor changes]
    J -->|Not met| L[Remediate flaw or manage exception]
    L --> F
    K --> M[Re-evaluate when architecture / threats change]
    M --> B
```

The chain consists of distinct artifacts:

| Artifact | Question answered | Example |
| --- | --- | --- |
| **Asset** | What needs protection? | Production database secret and release image integrity |
| **Threat scenario** | What does the actor do, under what conditions, causing what harm? | Holder of leaked CI token pushes a replacement image to production repo |
| **Control objective** | What is the desired secure state? | Only artifacts from the trusted release pipeline enter production |
| **Security requirement** | What **must** the system/process guarantee? | Production deployments must be rejected if the image fails provenance verification policy |
| **Implementation/control** | Which mechanism realizes the requirement? | Registry ACLs, digest pinning, artifact signing, and admission policy |
| **Acceptance criterion** | When is the requirement considered met? | Compliant image is admitted; wrong signer/digest is rejected |
| **Verification evidence** | What facts prove the result? | Admission decision, CI run record, digest, policy version, timestamped logs |
| **Residual risk** | What risk remains after controls? | If signing identity or build pipeline is compromised, malicious artifacts can still be signed |

Do not confuse a tool with a requirement. Saying “use Trivy” is an implementation choice; it does not specify **what is scanned, when, failure thresholds, who approves exceptions, or whether releases halt when unresolved**. Similarly, “has NetworkPolicy” does not prove the CNI enforces blocking unauthorized traffic.

### 1.1. Minimum Prerequisites

Before writing requirements, gather:

- Diagrams of assets, data, identities, and **trust boundaries** of the actual system.
- Threat scenarios with stable IDs (`T-001`, `T-002`...), specifying actor, entry point, preconditions, initial privileges, attack path, and impact.
- Existing permissions and controls alongside **confidence levels**: verified, assumed, or unknown.
- Organizational risk evaluation criteria: impact, likelihood, exposure, detection capability, and applicable regulatory/business rules.
- Owners for application, CI/CD, registry, platform, and security; authorized environments for testing.

When details are missing, create a requirement to **verify assumptions** with a due date and owner. Never silently convert `Unknown` into “secure” or “definitely exploitable”.

## 2. Writing Threat Scenarios Specific Enough to Derive Requirements

Practical phrasing template:

> **T-[ID]:** Starting with `[actor + T0 privileges]`, via `[entry point/boundary]`, if `[preconditions]`, the actor can `[action]` against `[asset]`, resulting in `[impact]`. Existing controls: `[verified/unverified]`.

Supply chain example:

**T-IMG-01:** An actor using registry credentials with push rights to `team/catalog` can alter the content behind a deployed tag if production trusts mutable tags and lacks artifact verification policies; as a result, production can run an image outside approved releases.

Runtime example:

**T-POD-02:** If an API contains an exploitable code-execution bug in the container and the Pod auto-mounts a service account token authorized to read namespace Secrets, an actor can exercise that right to read Secrets unrelated to the app's needs, exposing credentials and expanding blast radius.

Network example:

**T-NET-03:** If a Pod is compromised and has unrestricted egress, an actor can connect to internal services the workload does not need and probe weak access controls to reach other data.

Distinguish these three examples from **assertions of current reality**. In a real project threat model, conditions like “registry uses mutable tags”, “service account holds broad permissions”, and “CNI enforces NetworkPolicy” must be verified. Only then can the team reliably assess risk and prioritize.

### 2.1. Routing Each Threat Scenario to One of Four Treatments

| Treatment | Meaning | When appropriate | What to record |
| --- | --- | --- | --- |
| **Mitigate** | Add or tighten controls to reduce likelihood/impact | Technical or procedural controls are feasible | Requirement, owner, test, residual risk |
| **Avoid** | Remove the risky feature or access path | Entry path is unnecessary | Evidence path is closed; verify zero remaining dependencies |
| **Transfer/Share** | Allocate responsibility or impact via contract/service | Infrastructure partner or contractual terms apply | Responsibility boundary, SLA, evidence, residual risk |
| **Accept (controlled)** | Temporarily defer fixing under approved trade-off | Authorized approver, expiration, and tracking plan exist | Rationale, owner, scope, expiry, compensating controls, re-evaluation criteria |

Transferring responsibility or accepting risk **does not eliminate the risk**. Never let an unowned exception turn into a permanent bypass on release pipelines.

## 3. Writing Actionable and Testable Security Requirements

A strong requirement states the **desired secure behavior or condition**, rather than naming a product or tool. Suggested formula:

> **SEC-[ID]:** Within `[scope/environment]`, `[subject or component]` **MUST** `[enforce/prevent action]` on `[target]` under `[conditions/limits]`. On violation, the system `[rejects/alerts/isolates]`. Verified by `[test and evidence]`.

Examples:

| Insufficient statement | Concrete requirement | Corresponding verification |
| --- | --- | --- |
| “Protect images.” | `SEC-IMG-01`: Production accepts only images referenced by digest that satisfy organizational trust policy at deploy time | Valid artifact passes; non-compliant image is rejected by admission; digest and policy version recorded |
| “Run containers securely.” | `SEC-RUN-01`: API workloads run with non-zero UID, block privilege escalation, drop unneeded capabilities, and apply approved baseline seccomp profile | Compliant Pod starts; violating Pod is rejected by admission; runtime spec reconciled |
| “Limit Kubernetes permissions.” | `SEC-IAM-01`: `catalog-api` has no Secret read or workload edit permissions absent business need | Review RoleBindings/ClusterRoleBindings; verify RBAC; audit denied accesses |
| “Block unneeded network access.” | `SEC-NET-01`: Pods allow egress solely to DNS and databases defined in the flow matrix | Allowed connections succeed; unallowlisted destinations fail on enforcing CNI |
| “Do not leak secrets.” | `SEC-SEC-01`: Production secrets are absent from Dockerfiles, image layers, build logs, and public artifacts | Inspect source, protected logs/artifacts, and secret scans; test build flow verified |
| “Enable monitoring.” | `SEC-DET-01`: Unexpected process creation events in API containers must reach the monitoring system within approved operational latency | Trigger benign controlled test event; verify alert, timestamp, and owner routing |

Thresholds such as alert latency, release-blocking severities, or rotation intervals must be agreed upon from organizational needs and system capabilities. Avoid inventing arbitrary numbers and calling them universal standards.

### 3.1. Six Attributes of a Quality Requirement

1. **Clear scope:** `prod` vs. `staging`, namespace, workload type, repository, release path; avoid “everywhere” without defining coverage.
2. **Risk-linked:** ties to at least one threat ID, asset, and control objective. One requirement can mitigate multiple scenarios.
3. **Normative language and observable behavior:** “MUST reject”, “MUST log”, “MUST NOT mount token”, instead of “should be secure”.
4. **Objective acceptance criteria:** explicit pass/fail criteria covering both valid and violating cases; never subjective judgment.
5. **Ownership and timing:** who implements, who verifies, rollout milestone, exception workflow, and review date.
6. **Enforceability:** admission/CNI/runtime tooling actually supports the feature; do not require unsupported capabilities without documenting dependencies.

### 3.2. Distinguishing Functional Security Requirements from Assurance Requirements

**Control/behavioral requirements** state what the system must do: allow only trusted images, block privileged containers, scope workload Secret reads. **Assurance/verification requirements** state the proof required that controls work: policy tests run every release; admission outcomes and audit logs are retained; exception lists undergo periodic review.

For example, `SEC-IMG-01` requires admission to block non-compliant images, while `SEC-ASSURE-01` requires the release pipeline to retain admission test records capturing image digest, policy revision, timestamp, and approver. Both reinforce each other; static manifest checks alone do not prove admission enforces rules in the live cluster.

## 4. Prioritizing Requirements by Risk and Protection Level

Not every finding warrants an immediate hard gate. Decisions weigh **asset impact**, reachability, exploit preconditions, privilege breadth, control reliability, and evidence confidence. A `High / Medium / Low / Unverified` scale works until a formal scoring system exists.

For instance, a high-severity CVE in an unused or unreachable library differs in priority from an easily reachable code-execution bug on a production API. Still, never infer “unused → zero risk” without evidence. For image scanning, CVSS/EPSS/KEV and environmental context are triage **inputs**, not substitutes for scenario and impact analysis.

A backlog row should contain at least:

| Field | Example | Note |
| --- | --- | --- |
| `threat_id` | `T-IMG-01` | Stable ID linking back to threat model |
| `requirement_id` | `SEC-IMG-01` | One requirement may map to multiple threat IDs |
| `risk_level` + rationale | High, because production image can be replaced if push token leaks | Keep rationale, not just label |
| `assumption/confidence` | Registry tags mutable; admission status unverified | Separate observed/assumed/unknown |
| `owner` | Platform + security reviewer | Single clear coordinating owner |
| `acceptance` | Image violating trust policy is rejected | Testable, including negative tests |
| `evidence_link` | CI test record and admission audit | Never embed credentials/secrets in tickets |
| `due_date/status` | Target release milestone; `In progress` | Never mark done upon code merge alone |
| `residual_risk/exception` | Risk of signing identity compromise; time-bound exception if any | Re-validated post-deployment |

### 4.1. Selecting Checkpoints Across the Lifecycle

| Milestone | What to prevent / prove | Example tests and retained info |
| --- | --- | --- |
| **Design/review** | Wrong trust diagram, missing owner, flawed trust assumptions | Threat-model review, security requirement checklist, ADRs |
| **PR/pre-merge** | Leaked secrets, malicious dependencies, non-compliant Dockerfile/manifests | Secret scanners, SCA, static policy validation, unit tests |
| **Build** | Unknown artifact origin, over-privileged runners | Isolated builders, SBOMs, provenance, image scans, build logs |
| **Release/registry** | Wrong repo pushes, tag/artifact tampering, untrusted signers | ACL tests, digests, signatures/attestations, registry audits |
| **Pre-deploy/admission** | Non-baseline Pods/images | Admission policy tests in staging cluster, deploy by digest |
| **Runtime** | Privilege escalation, lateral movement, anomalous secret reads | Runtime behavior tests, network checks, audit/alert verification |
| **Periodic/post-incident** | Drift, new CVEs, policy edits, lost telemetry | Re-scans, access reviews, threat-model updates, incident drills |

For mandatory production controls, decide which gates **fail closed** if outputs are missing or tools error out. An alert dashboard nobody monitors does not satisfy a preventive requirement.

## 5. Matrix Mapping Threats to Requirements and Tests

The matrix below illustrates coverage from supply chain to runtime. IDs and requirements are examples; adapt them to your actual architecture, ownership, risks, and organizational policy.

| Threat ID / risk | Minimum security requirement | Positive check (allowed) | Negative check (must be blocked/detected) | Enforcement point and owner |
| --- | --- | --- | --- | --- |
| `T-BLD-01`: untrusted PR input compromises runner/secrets | `SEC-CI-01`: untrusted PRs cannot access release credentials; jobs hold minimal rights | Valid PR checks pass without secrets | PR job cannot read release secrets or push prod; CI logs prove | CI policy, DevOps |
| `T-DEP-01`: altered dependency goes unnoticed | `SEC-SBOM-01`: every release image includes a digest-bound SBOM stored with release evidence | SBOM for valid image is retrievable and matches digest | Release missing SBOM is blocked or governed by approved exception | Build/release pipeline, AppSec |
| `T-CVE-01`: image has unaddressed vulnerabilities | `SEC-SCAN-01`: images are scanned; policy-exceeding findings must be fixed or hold time-bound exceptions | Policy-compliant image releases | Non-compliant image blocked without approval | Scanner/gate, AppSec + app owner |
| `T-IMG-01`: artifact tampered with | `SEC-IMG-01`: production deploys only by digest meeting approved trust policy | Approved release image admitted | Wrong signer/registry/digest or missing attestation rejected | Registry + admission, Platform |
| `T-POD-01`: Pod holds excessive Linux privileges | `SEC-POD-01`: Pods meet non-root, dropped capabilities, no privilege escalation, approved seccomp baseline | Compliant Pod starts | Privileged or non-seccomp Pod rejected | Admission/runtime, Platform |
| `T-IAM-01`: Pod token reads unneeded Secrets | `SEC-RBAC-01`: workloads not calling API mount no token; SA has no Secret read rights | App runs without API token | SA cannot `get/list` Secrets; unauthorized queries denied | Kubernetes RBAC/SA, Platform |
| `T-SEC-01`: secret leaked in artifacts | `SEC-SECRET-01`: credentials absent from images, source, build logs, and published artifacts | Build using approved secret mounts completes | Dummy canary secret absent from image/layers/logs | CI/build + secrets, DevOps |
| `T-NET-01`: lateral movement from compromised Pod | `SEC-NET-01`: default-deny plus allowlist matching business flows; CNI enforces | Pod reaches selected database and DNS | Pod blocked from non-allowlisted endpoints | CNI/NetworkPolicy, Platform |
| `T-OBS-01`: anomalous process goes undetected | `SEC-DET-01`: selected runtime behavioral alerts reach owned on-call queue | Normal activity triggers low noise | Benign test event fires alert and is logged | Runtime sensor + SIEM, SecOps |
| `T-IR-01`: leaked credential not revoked promptly | `SEC-IR-01`: playbook exists to revoke and redeploy verified images | Staging rotate/redeploy drill succeeds | Drill confirms revoked credential no longer works | IAM/incident process, Security + SRE |

**One threat may need multiple controls; one control may mitigate multiple threats.** For example, `runAsNonRoot` curbs process abuse post-foothold yet cannot stop malware injected during build. Avoid marking `T-IMG-01` “mitigated” merely because the container runs non-root.

### 5.1. Building a Many-to-Many Traceability Matrix

```mermaid
flowchart LR
    T1[T-IMG-01: image substitution] --> R1[SEC-IMG-01: trust admission]
    T1 --> R2[SEC-REG-01: restrict push rights]
    T2[T-BLD-01: CI compromise] --> R2
    T2 --> R3[SEC-CI-01: isolate runner/secrets]
    R1 --> V1[VER-IMG-01: admission policy tests]
    R2 --> V2[VER-REG-01: registry access tests]
    R3 --> V3[VER-CI-01: PR job permission tests]
    V1 --> E1[Evidence: admission decision]
    V2 --> E2[Evidence: ACL + audit]
    V3 --> E3[Evidence: CI run + token scope]
```

Use distinct IDs for **threats**, **requirements**, **verifications**, and **evidence** so designs can evolve without losing traceability: one test can verify multiple requirements, and one requirement can span static checks, integration tests, and runtime tests.

## 6. Decomposing One Scenario into Requirements: From RCE to Secret Disclosure

**Example scope:** `catalog-api` runs in namespace `catalog-prod`, receives HTTP from ingress, and accesses a business database; the app **does not need to call the Kubernetes API**. The initial actor is an HTTP client; **assume the possibility** of code execution via an app flaw without claiming a real flaw exists.

```mermaid
flowchart LR
    A[HTTP client] -->|Crafted input| B[API process]
    B -. If RCE exists .-> C[Executes under process UID]
    C -. If SA token exists .-> D[Kubernetes API]
    D -. If RBAC is broad .-> E[Secret]
    E -. If credential is authorized .-> F[Database / data]
    C -. If egress is broad .-> G[Other internal services]
```

Never jump straight from `RCE` to `cluster-admin`; every edge along the chain requires its own precondition and control.

| Attack chain step | Assumption to check | Derived requirement | Tests / evidence |
| --- | --- | --- | --- |
| HTTP → API process | Public endpoints, authn/authz, active dependencies | `SEC-APP-01`: sensitive endpoints and data enforce authn/authz and input checks | Endpoint inventory, resource authz tests, scans, regression tests |
| Foothold → Linux privileges | Process UID, capabilities, volumes/mounts, seccomp | `SEC-POD-01`: non-root, no privilege escalation, minimal capabilities, seccomp, file limits | PodSpec, admission negative tests, runtime permission tests |
| Pod → Kubernetes API | Is token mounted? Does Pod need API calls? | `SEC-RBAC-01`: disable token auto-mount when unused; grant no Secret read bindings | SA/Pod config, RBAC permission checks, denied audits |
| Pod → internal services | Are CNI enforcement and NetworkPolicy active? | `SEC-NET-01`: egress restricted strictly to required database and DNS | Allowed-flow passes, disallowed-flow fails, CNI flow records |
| Secret → data | What scope does DB credential hold? Is rotation active? | `SEC-DATA-01`: per-workload/schema credentials, rotation, access audits | DB grants review, secret lifecycle, test access records |
| Anomaly → detect and respond | Do runtime telemetry and audits leave the Pod? | `SEC-DET-01`, `SEC-IR-01`: monitoring, owned alerts, isolation/revocation playbooks | Benign event drills, log trails, IR records |

From this scenario, pick requirements **prioritized by direct danger and effective privileges**. If the workload mounts no token and has no RBAC, the “read Kubernetes Secret via SA token” path shrinks substantially; still assess database/cloud credentials actually used by the app. Least privilege shrinks blast radius without removing the need to patch the app.

## 7. From Requirements to Acceptance Criteria and Test Cases

To verify a requirement, do not ask only “is this setting present?”—also ask **“do legitimate workflows still work, are forbidden actions actually blocked, and is the evidence trustworthy?”**. Most security controls require both **positive tests** and **negative tests**.

### 7.1. Given / When / Then Criteria Templates

**Requirement `SEC-IMG-01` — admission rejects images failing provenance policy**:

```gherkin
Feature: Controlling images deployed to production

Scenario: Admit valid release image
  Given the production namespace enforces image verification policy
  And the image is referenced by digest with policy-compliant provenance
  When a request is made to create a Pod using that image
  Then admission permits the request
  And the decision, digest, and policy revision are recorded as evidence

Scenario: Reject untrusted image
  Given the same namespace and active policy
  And the image lacks compliant signer or provenance conditions
  When a request is made to create a Pod using that image
  Then admission rejects the request
  And the system logs the reason and evaluated identity/policy
```

Important nuance: **default Pod Security Admission does not verify image signatures**. Enforcing signer/provenance rules requires integrating an actual verification mechanism, such as a policy engine/admission controller, and testing that mechanism directly. If the verifier temporarily goes down, follow a pre-approved fail-open/fail-closed rule; never silently treat verification errors as “passed”.

**Requirement `SEC-RBAC-01` — workloads not needing the Kubernetes API receive no Secret read rights**:

```gherkin
Feature: Kubernetes identity of catalog-api

Scenario: Application operates under least privilege
  Given the Pod does not auto-mount a service account token
  And the application accesses only its authorized database
  When the application starts and handles business flows
  Then authorized business flows succeed normally

Scenario: Secret read permission is denied
  Given the catalog-api service account identity
  When get or list Secret requests are checked against RBAC
  Then requests are denied in the relevant namespace
  And no RoleBinding/ClusterRoleBinding grants a read path
```

`kubectl auth can-i get secrets = no` speaks strictly to **the queried action and scope**. If the threat requires protecting all namespaces, verify every relevant scope plus indirect permissions (`create pods`, `patch deployments`, launching workloads referencing secrets...). Also inspect cloud IAM and externally injected secrets.

### 7.2. Designing Falsifiable Tests

A requirement typically needs three complementary types of evidence:

| Type | Verification question | Example and limitations |
| --- | --- | --- |
| **Static/configuration** | Is the policy declared properly? | Manifest sets `readOnlyRootFilesystem: true`; does not prove runtime compliance |
| **Enforcement/integration** | Does the platform actually reject violations? | A Pod requesting `privileged: true` is blocked by Pod Security Admission on a test cluster |
| **Runtime/operational** | During live operation, are privileges and monitoring accurate? | Pod cannot write root FS, and test behavioral alerts reach the on-call owner |

If only a static linter reports `PASS`, record the exact scope as **manifest meets static rules**, never inflating it to “every running Pod in the cluster complies”. An admission policy might skip a namespace; a sensor might be offline on a node; NetworkPolicy might lack CNI support. Test operational coverage directly.

### 7.3. Adding Negative Tests for Bypass Paths

Controls are tested superficially if only one naive case is checked. Examples:

- Image controls: beyond wrong signers, test images **signed by an untrusted signer**, images lacking mandatory attestations, and re-tagged images pointing to different digests.
- RBAC controls: beyond `get secrets`, inspect `list`, `watch`, rights to modify workloads referencing identities/volumes, and unexpected namespaces.
- Network controls: beyond blocked IPs, test Pod → Pod, Pod → service, Pod → DNS, Pod → metadata/Internet per CNI capabilities. Do not assume NetworkPolicy covers every traffic type.
- Secret controls: inspect source, build context, image layers, logs, artifacts, and log viewer permissions; deleting a token in a final layer does not guarantee removing it from caches/prior layers.
- Runtime monitoring: test sensors across Pod restarts/rescheduling and verify events still reach the backend.

Conduct potentially disruptive tests only in **authorized test environments** with dummy data and credentials; never use real credentials or stage production intrusions to “prove” controls.

## 8. Implementation Example: Non-Root and Default-Deny on Kubernetes

**Problem:** `catalog-api` serves HTTP 8080, does not use the Kubernetes API, needs scratch writes only in `/tmp`, and needs egress to the database and DNS. From the threat model, the team defines:

- `SEC-POD-01`: Pods must run non-root, block privilege escalation, drop all unneeded Linux capabilities, and use baseline seccomp.
- `SEC-FS-01`: root filesystem is read-only; only `/tmp` has non-persistent scratch storage.
- `SEC-RBAC-01`: no automatic Kubernetes token mount; zero API rights when unneeded.
- `SEC-NET-01`: default-deny ingress/egress, permitting only flows in the connectivity matrix.
- `SEC-IMG-01`: images deploy by real digest; provenance/attestation verification enforced at the appropriate gate.

### 8.1. Reference Manifest for Namespace and Workload

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: catalog-prod
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-api
  namespace: catalog-prod
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: catalog-prod
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      serviceAccountName: catalog-api
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.com/catalog/api@sha256:REPLACE_WITH_VALID_IMAGE_DIGEST
          ports:
            - name: http
              containerPort: 8080
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
          volumeMounts:
            - name: scratch
              mountPath: /tmp
      volumes:
        - name: scratch
          emptyDir:
            sizeLimit: 32Mi
```

**Usage notes:** `REPLACE_WITH_VALID_IMAGE_DIGEST` is a placeholder; replace with a tested, verified digest before deploying. This snippet omits Service, liveness/readiness probes, image pull identity, database credentials, and signature admission policies; add them per your architecture. Ensure binaries/images and file ownership match UID/GID 10001. `fsGroup` manages group ownership on supported volumes, yet actual `/tmp` write permissions still need testing. `readOnlyRootFilesystem` does not automatically make mounted volumes read-only.

PSA `restricted` checks Pod Security Standards at Pod creation; it does not verify image signers or RBAC. Before turning on `enforce` in an existing namespace, audit running workloads and fix incompatible ones. Verify admission against **actual Pod creation on a test cluster**, rather than relying solely on Deployment object creation succeeding.

### 8.2. Network Policies and Verification Conditions

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: catalog-api-default-deny
  namespace: catalog-prod
spec:
  podSelector:
    matchLabels:
      app: catalog-api
  policyTypes:
    - Ingress
    - Egress
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: catalog-api-allow-database
  namespace: catalog-prod
spec:
  podSelector:
    matchLabels:
      app: catalog-api
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: catalog-db
      ports:
        - protocol: TCP
          port: 5432
```

This illustrates **default-deny for Pods labeled `app: catalog-api`**, alongside allowing egress to `app: catalog-db` Pods **in the same namespace** on TCP 5432. It **does not open DNS** or **ingress from an ingress controller**; model both flows and add allow rules matching actual cluster labels/namespaces/IPs. If the database sits in another namespace, use proper `namespaceSelector`/`podSelector` rules and verify labels.

Kubernetes NetworkPolicies form a **union** of all policies selecting a Pod; one default-deny policy does not override another allow policy. Policies take effect only if the CNI enforces NetworkPolicy; host, node, DNS, and special traffic paths may need extra controls. Thus, `SEC-NET-01` closes only after **allowed connectivity tests pass** and **non-allowlisted connectivity tests fail** in the target environment.

### 8.3. Verification Checks to Document in Runbooks

Example commands using authorized namespaces and identities to inspect config or test in a staging cluster:

```bash
# Verify namespace policy labels and workload configuration
kubectl get namespace catalog-prod --show-labels
kubectl -n catalog-prod get deployment catalog-api -o yaml
kubectl -n catalog-prod get serviceaccount catalog-api -o yaml

# Inspect active Roles and Bindings in the namespace
kubectl -n catalog-prod get roles,rolebindings

# Test a specific permission of the service account if impersonation is permitted
kubectl auth can-i get secrets \
  --as=system:serviceaccount:catalog-prod:catalog-api \
  -n catalog-prod
kubectl auth can-i list secrets \
  --as=system:serviceaccount:catalog-prod:catalog-api \
  -n catalog-prod

# Inspect network policy configuration and Kubernetes events
kubectl -n catalog-prod get networkpolicy -o yaml
kubectl -n catalog-prod get events --sort-by=.lastTimestamp
```

`--as` requires appropriate **impersonate** permissions; if unavailable, use a dedicated test account and platform-team verification workflow. A `no` result reflects only the queried action/namespace; expand the check matrix if the threat model involves creating Pods, patching Deployments, or reading Secrets elsewhere.

To test `SEC-POD-01`, in a test namespace enforcing PSA `restricted`, attempt creating (a) a compliant Pod and (b) a Pod requesting `privileged: true` or missing mandatory settings; confirm (a) is admitted and (b) is rejected, retaining events/admission responses. **Never treat `kubectl apply --dry-run=client` as admission proof**: client dry-run skips API server policy evaluation. Server dry-run provides partial validation, yet live admission/runtime tests remain necessary alongside policy/webhook context in an authorized cluster.

To test `SEC-FS-01`, run a benign runtime check under the non-root identity: read expected resources, write a scratch file in `/tmp`, and confirm writes to an unmounted root filesystem path are blocked. Never assume containers include a shell or `touch`; for distroless images, use a test harness or authorized test container in a test cluster.

To test `SEC-NET-01`, use a test client in the same namespace with matching labels/workload identity, testing approved targets/ports plus an unallowlisted target. Collect dataplane flow logs if available. A failed connection proves policy enforcement only after ruling out broken DNS, closed ports, or external firewalls; reconcile rules, CNI logs, and control tests.

## 9. Structuring Verification Pipelines Across Image and Workload Lifecycles

Well-governed pipelines schedule checks based on **when new information arises and which privileges exist at that stage**. Test early to lower fix costs, and test at enforcement points to avoid mistaking config checks for runtime enforcement.

### 9.1. Illustrative Flow

```mermaid
flowchart TD
    A[Pull request] --> B[Review + unit/security tests]
    B --> C{PR gate passed?}
    C -->|No| F[Block merge, open issue]
    C -->|Yes| D[Isolated build with least privilege]
    D --> E[Image digest + SBOM + scan]
    E --> G{Risk policy passed?}
    G -->|No| H[Patch/fix or approved exception]
    G -->|Yes| I[Release signing / provenance]
    I --> J[Registry restricted push]
    J --> K[Deploy staging + admission tests]
    K --> L{Policy + regression passed?}
    L -->|No| F
    L -->|Yes| M[Approved deployment]
    M --> N[Runtime monitoring / access audit]
    N --> O[Continuous verification]
    O --> A
```

This diagram is conceptual, **not copy-paste CI commands**. Job names, tools, and thresholds must fit actual tooling. Signing/attestation should run under a trusted release identity after passing policy gates; signing keys and production credentials must never enter jobs processing untrusted PRs.

### 9.2. Five Questions Every Gate Must Answer

1. **Scope:** which commits, image digests, namespaces, policy revisions, or clusters are checked?
2. **Decision source:** which rules, rule versions, signing identities, and vulnerability feeds apply?
3. **Pass/fail:** what defines success, misconfiguration, missing results, tool errors, timeouts, and false positives?
4. **Consequence:** block merge/release/deploy, warn only, or require approval and exception?
5. **Evidence:** who stores it, where, for how long, and how does it link back to threat IDs / requirement IDs?

For mandatory controls like trusted image origin or banning privileged Pods, the safe default is **blocking deployment when verification fails or cannot complete**. Fail-closed behavior must be organizationally approved alongside recovery procedures if controllers or attestation stores go down; never permanently disable gates under release pressure.

### 9.3. Separating Technical Gates from Risk Acceptance Decisions

Suppose image scanning flags a high-severity CVE. A naive severity-only rule might block harmlessly unused libraries or miss lower-scored flaws actively exploited in your environment. Practical flow:

1. Identify affected **image digest, package, version, CVE, exposure surface, and execution path**.
2. Assess feasible patches/fixes, impact, and urgency per organizational policy.
3. If immediate remediation is infeasible, record an exception with accountable owner, rationale, compensating guardrails, and expiration date.
4. The gate passes strictly within the approved exception scope; all outcomes and decisions are audited.
5. Re-evaluate when new CVEs, updated advisories, or image/app changes occur; prior exceptions never auto-carry over to new image digests.

`SBOMs` trace components and versions, `image scans` uncover known risks, `provenance` describes build origin/process, and `signatures` bind artifacts to signing identities under trust policy. They answer **different questions** and must link via a **specific digest** so evidence is never misattributed across images.

## 10. Designing Verification Evidence and Managing Results

Simply saying “tests ran” is insufficient for reviews or incident response. Useful evidence records **context, versions, expected state, observed state, and reproducibility**.

### 10.1. Minimum Evidence Schema

| Field | Meaning | Example (illustrative) |
| --- | --- | --- |
| `evidence_id` | Unique identifier | `EV-IMG-2026-01` |
| `threat_ids` / `requirement_ids` | Traceability back to threats and controls | `T-IMG-01`, `SEC-IMG-01` |
| `verification_id` | Test executed | `VER-IMG-NEG-01` |
| `environment` | Applicable cluster/namespace/runner/repo | `staging`, `catalog-test` |
| `subject` | Tested artifact/workload/identity | Image digest, service account, Pod UID |
| `policy_version` | Evaluated control version | Git revision of admission policy |
| `expected` / `observed` | Expected and observed outcomes | `deny` / `deny` |
| `result` | `PASS`, `FAIL`, `INCONCLUSIVE` | `PASS` only when all conditions hold |
| `timestamp` / `owner` | When and who is accountable | UTC timestamp, Platform team |
| `evidence_reference` | Protected log/report location | URI to CI report and audit event |
| `limitations` | Significant caveats | CNI test ran on staging only; no production flow evidence yet |

### 10.2. Example Verification Record (Sample Data, Not Executed)

```yaml
evidence_id: EV-IMG-EXAMPLE-001
threat_ids:
  - T-IMG-01
requirement_ids:
  - SEC-IMG-01
verification_id: VER-IMG-NEG-01
environment: staging-security-test
subject:
  workload: catalog-api
  image_digest: sha256:REPLACE_WITH_VERIFIED_DIGEST
policy_version: git-revision-of-admission-policy
test:
  condition: reject_image_without_required_provenance
  expected: DENY
  observed: DENY
  result: PASS
timestamp_utc: REPLACE_WITH_TEST_TIMESTAMP
owner: platform-security
evidence_reference: REPLACE_WITH_INTERNAL_CI_RESULT_LINK
limitations:
  - This is illustrative data; no test has been run here.
```

**This is a record template, not live test evidence.** In practice, populate results from real test runs/tools. Never store tokens, Secret values, private keys, or unredacted sensitive data in reports. For audit or forensic evidence, enforce access control, retention, synchronized timestamps, integrity, and reproducibility matching criticality.

### 10.3. Categorizing Results to Prevent False “PASS” Reports

| Status | Condition | Next action |
| --- | --- | --- |
| `PASS` | Scoped test evidence exists; expected matches observed | Attach evidence, monitor drift/re-test schedule |
| `FAIL` | Requirement violated or unauthorized behavior permitted | Block gate per policy, open issue, fix root cause |
| `INCONCLUSIVE` | Missing evidence, broken test environment, or enforcement unmeasurable | Investigate and re-run; never count as PASS |
| `NOT_APPLICABLE` | Scenario proven outside workload scope | Document rationale and scope proof; revisit upon changes |
| `EXCEPTION_APPROVED` | Risk accepted temporarily by authorized owner | Track expiry, compensating controls, and periodic review |

A test saying “connection to database failed” may be `INCONCLUSIVE` if the database was down, because app/infra failures look identical to NetworkPolicy blocks. Tests need controls, stable environments, and proof from the actual enforcing component.

### 10.4. Maintaining Traceability as Updatable Data

Use the following matrix as the hub for turning threat models into action:

| Threat | Requirement | Implementation owner | Verification | Evidence | Status / next action |
| --- | --- | --- | --- | --- | --- |
| `T-IMG-01` | `SEC-IMG-01` | Platform | `VER-IMG-POS`, `VER-IMG-NEG` | None yet | Set up admission engine and tests |
| `T-POD-02` | `SEC-POD-01`, `SEC-RBAC-01` | Platform + App | `VER-POD-NEG`, `VER-RBAC` | None yet | Audit PodSpec, SA/RBAC on staging |
| `T-NET-03` | `SEC-NET-01` | Network/Platform | `VER-NET-ALLOW`, `VER-NET-DENY` | None yet | Verify CNI + flow matrix |
| `T-IR-01` | `SEC-DET-01`, `SEC-IR-01` | SecOps/SRE | `VER-ALERT`, `VER-REVOKE` | None yet | Run documented safe drill |

All rows above currently lack **evidence**. This lesson cannot assume any project is secure. In live operations, link requirements to issues/PRs, policies, CI jobs, release digests, and audit artifacts. When a policy or app changes, affected tests and scenarios are immediately identifiable.

## 11. Operating the Loop: From Failure Discovery to Re-Verification

### 11.1. When Verification Fails

Suppose negative testing for `SEC-POD-01` reveals a `privileged: true` Pod can still be created in the target namespace. Sequence:

1. **Capture evidence and scope:** namespace policies, Pod YAML, Kubernetes/admission controller versions, events, and timestamps. Do not declare “cluster insecure” before verifying which policies are enabled.
2. **Classify failure type:** wrong requirement, missing manifest field, admission disabled, exempted namespace, broken webhook, or wrong test cluster?
3. **Contain interim risk:** block risky workload creation via RBAC limits or governed deployment paths within authority.
4. **Fix root cause:** update policy/enforcement/coverage and prevent unintended exemptions while keeping valid workloads healthy.
5. **Re-run positive + negative tests:** verify compliant Pods start and violating Pods fail; archive new records with policy revision.
6. **Update matrix:** threat, requirement, outcome, residual risk, review date. If a new design flaw surfaced, update the threat model.

“Fixing just to make tests green” without checking valid workloads can cause outages leading to emergency policy rollbacks. Positive tests ensure security controls do not break operations.

### 11.2. When Granting an Exception Is Necessary

Suppose a legacy container cannot immediately enable `readOnlyRootFilesystem` because it caches to the root filesystem. Record a governed exception:

```yaml
exception_id: EX-POD-EXAMPLE-01
related_threats:
  - T-POD-01
related_requirements:
  - SEC-FS-01
scope:
  environment: staging
  namespace: catalog-test
  workload: legacy-api
reason: application_writes_to_root_filesystem
owner: application-owner
approver: designated-risk-owner
expiry: REPLACE_WITH_APPROVED_EXPIRY
compensating_controls:
  - restrict_filesystem_permissions_and_mounts
  - keep_process_non_root
  - strengthen_runtime_file_change_alerting
remediation: move_writable_cache_to_dedicated_volume
recheck: repeat_positive_and_negative_runtime_filesystem_tests
```

This is an **exception template**, not an approved exception or ready-to-apply policy object. Compensating controls must have operational evidence. Scope and duration must stay tight; upon expiry, re-evaluate and let release workflows enforce policy rather than silently extending waivers.

### 11.3. Updating Threat Models on Trigger Events

Re-assess requirements and tests whenever any of these occur:

- Adding public APIs, webhooks, file ingestion paths, partner integrations, or new sensitive data.
- Changing Dockerfiles/base images, key dependencies, build tools, CI runners, token rights, or artifact stores.
- Changing registry ACLs, image signing mechanics, admission policies, release workflows, or GitOps controllers.
- Altering service accounts, RoleBindings/ClusterRoleBindings, cloud IAM roles, secret managers, or credential lifecycles.
- Adding namespaces/node pools, changing CNI, NetworkPolicy, service meshes, or ingress/egress paths.
- New relevant CVEs/advisories, detected drift, credible runtime alerts, or failed response drills.

For each change, trace **affected assets and trust boundaries → threat IDs → requirement IDs → test IDs**. Unrelated tests need not re-run blindly; however, drift-prone or real-time-dependent controls require scheduled periodic re-verification.

## 12. Effectiveness Metrics: Measuring Protection Rather Than Counting Tools

Useful dashboards highlight **coverage, trustworthiness, and response speed**. Metrics below are suggestions; define denominators, data sources, and cadence before adopting.

| Metric | Calculation / definition | Decisions supported | Common misinterpretations |
| --- | --- | --- | --- |
| **Traceability coverage** | Priority threats with requirement + owner + test / total priority threats | Which threats lack actionable follow-through | Having a linked test does not mean the test passed |
| **Enforcement coverage** | In-scope workloads under active policy enforcement / total in-scope workloads | Spot namespaces/clusters lacking policies | Checking manifests without runtime testing misleads |
| **Negative-test pass rate** | Valid negative tests proving forbidden acts blocked / total properly executed negative tests | Uncover enforcement gaps or new bypasses | Tests must include bypass paths, not trivial checks |
| **Evidence freshness** | Share of evidence within policy re-verification period | Identify changed or stale controls | Old evidence may not cover new images/policy revisions |
| **Exception exposure** | Count and severity of active/expired exceptions | Unresolved risk and remediation investment areas | Counting exceptions misses blast radius without scope |
| **Time to contain** | Time from confirmed detection to effective containment in drills/incidents | Improve playbooks, rights, or automation | Must define start/end milestones and data quality |
| **Credential scope review** | Share of key identities reviewed on schedule | Pinpoint overly broad CI/registry/SA/IAM rights | Rubber-stamp reviews do not prove reduced privileges |

100% scanned images can still coexist with missing admission checks, over-broad Pod permissions, or blind runtime compromise. Tie metrics back to **threat scenarios and control objectives**, not raw scanner execution counts.

## 13. Integrated Practice Exercise: From Threat Model to Evidence

### 13.1. Context

A development team runs `orders-api` in Kubernetes namespace `orders-prod`. It accepts HTTPS via ingress, uses PostgreSQL, and uses a secret to call a partner API. Code builds on CI, pushes to a private registry, and deploys via GitOps. The threat model lists four *hypothetical* scenarios:

| ID | Threat scenario | Information status |
| --- | --- | --- |
| `T1` | CI job processing untrusted PR inputs can reach production push credentials | Secret scope and runner isolation unverified |
| `T2` | Mutable registry tag can be swapped before production pulls image | Deployment observed referencing tag; signing/admission unchecked |
| `T3` | RCE in API could abuse Pod rights to read Kubernetes Secrets or call unneeded services | SA token, RBAC, CNI, and network policies unchecked |
| `T4` | Anomalous process in Pod triggers no alert or lacks an alert owner | No runtime detection drill results |

The goal is producing artifacts **ready to hand off to engineering and QA**. Never treat unverified risks as confirmed vulnerabilities.

### 13.2. Learner Tasks

1. Identify affected assets and actor/T0 privileges for each scenario; specify **preconditions** needed for the attack path to advance.
2. Write at least **six security requirements** with IDs, normative verbs, scope, owners, and failure behavior.
3. Pair each requirement with at least one **positive test** and one **negative test or denial check**; distinguish declaration checks from enforcement checks.
4. Build a `Threat → Requirement → Verification → Evidence` traceability matrix, marking `Unknown` where info is missing.
5. Assign gates to suitable CI/CD stages; specify handling for scanner failures, unavailable admission, and time-bound exceptions.
6. Choose one scenario and write a test-environment verification plan detailing test data, pass/fail criteria, log sources, owner, and disruption avoidance.
7. State residual risks once controls operate and one trigger event that forces updating the threat model.

### 13.3. Minimum Reference Solution for Comparison

| Threat | Sample requirement | Sample acceptance/test | Dependencies to confirm |
| --- | --- | --- | --- |
| `T1` | `SEC-CI-01`: PR workflows receive no production release/push tokens | Valid PR check passes; job cannot read release secrets or push production | Token scope, secret injection policy, runner isolation |
| `T2` | `SEC-IMG-01`: production deploys only by digest and trust policy | Trusted image passes; forged wrong-signer/provenance image fails on admission test cluster | Signature verification mechanism, policy, registry ACLs |
| `T3` | `SEC-POD-01`: non-root, drop capabilities, seccomp, no escalation | Compliant workload starts; privileged Pod rejected | PSA/admission coverage and node runtime |
| `T3` | `SEC-RBAC-01`: `orders-api` holds no unneeded K8s API rights | API runs without SA token; Secret reads denied | SA, Role/ClusterRoleBindings, cloud identity |
| `T3` | `SEC-NET-01`: egress allowlisted to DB/DNS, other targets denied | DB/DNS flows pass; non-allowlisted egress fails | NetworkPolicy, CNI enforcement, labels, metadata/network exceptions |
| `T4` | `SEC-DET-01`: test runtime event reaches owned alert queue | Benign test event fires right alert; disabled pipeline must never report PASS | Sensor coverage, alert routing, retention, on-call ownership |

Sample solutions do not prove scenarios are verified. Before marking `CLOSED`, learners must cite live evidence from a policy-enforcing environment and prove the workload **still functions correctly**. If a test cannot run due to missing access, mark `INCONCLUSIVE` and assign verification to the owner rather than marking `PASS`.

### 13.4. Complete Engineering Ticket Template

```text
ID: SEC-IMG-01
Title: Enforce trusted image admission for orders-api production
Linked threats: T2; T1 (related)
Asset: Integrity of production workload
Scope: orders-prod namespace, production release deployment
Owner: Platform Engineering
Reviewer: Application Security / Release Owner

Requirement:
  Production Pods MUST use an approved image digest and satisfy the
  image provenance/signature policy at admission time.

Acceptance criteria:
  A. Approved release digest is admitted and workload passes smoke test.
  B. Image outside approved signer/provenance rules is rejected.
  C. Admission controller failure follows documented fail-closed policy.
  D. Evidence records release digest, policy revision, decision and time.

Verification IDs: VER-IMG-01, VER-IMG-NEG-01, VER-APP-SMOKE-01
Evidence: Pending test in approved staging cluster
Dependencies: Admission verifier, registry IAM, trusted build identity
Residual risk: Signing identity / build compromise requires separate controls
Status: OPEN - evidence pending
```

When using a different issue tracker, preserve **field semantics** rather than exact syntax. What matters is that implementers know what to build, testers know what to observe, and reviewers can trace back to the threat model.

### 13.5. Exercise Grading Criteria

| Criterion | Meets expectations when |
| --- | --- |
| **Traceability** | Every priority threat links to at least one requirement and clear owner |
| **Scope accuracy** | Unconfirmed assumptions are flagged; no leaps from RCE to `cluster-admin` |
| **Measurability** | Requirements define pass/fail conditions and environment/resource context |
| **Bidirectional testing** | Tests verify valid behavior succeeds and violations are blocked/detected |
| **Real enforcement** | Never equates YAML/static scans with admission, RBAC, CNI, or runtime tests |
| **Credible evidence** | Includes ID, timestamp, artifact/policy revision, result, owner, limitations |
| **Failure handling** | Defines owner, remediation/exception path, residual risk, and re-test |

## 14. Common Mistakes When Turning Threat Models into Work

| Mistake | Why it is dangerous | How to fix |
| --- | --- | --- |
| Writing “install scanner” and marking threat solved | Running a tool proves neither gating, scope, triage, nor runtime rights | Write scoped requirements with release decisions, negative tests, and evidence |
| Requiring merely “zero CVEs” | Lacks practical thresholds, exploitability, and unpatched flaw handling | Govern via risk policy, workload context, and time-bound exceptions |
| Marking `PASS` after `kubectl apply` | API accepting YAML does not guarantee dataplane/runtime enforcement | Test live behavior; collect audit/admission/CNI evidence |
| Writing only positive tests | Leaves unknown whether forbidden actions still work | Add negative tests and critical bypass paths |
| Requiring “signed images only” without deploy-time checks | Untrusted artifacts can still be deployed | Enforce trust policies and admission verification at deploy gates |
| Using `kubectl auth can-i no` to declare cluster safety | Tests only one queried action/resource/namespace | Audit effective privileges and indirect paths per threat |
| Using NetworkPolicy instead of app authorization | Network filtering does not authenticate users or data rights | Pair authn/authz checks with network policies |
| Tracking exceptions in YAML comments | Easily forgotten, missing owners, expiries, and evidence | Use governed exception records with approvals, expiries, and compensating controls |
| Running sensors with no on-call alert owner | Generates data without response capability | Test end-to-end from sensor to on-call and playbooks |
| Failing to update models after architecture shifts | Old requirements/tests diverge from new rights or networks | Tie change reviews to threat IDs and re-verification schedules |

## 15. Design and Release Review Checklist

- [ ] Threat model specifies assets, actors, T0 privileges, entry points, trust boundaries, impacts, and assumption confidence.
- [ ] Every priority scenario has a risk treatment decision and requirement ID; no critical threat lacks an owner.
- [ ] Requirements state clear scope, mandatory behavior, failure conditions, owner, and due date.
- [ ] CI/registry permissions are segregated; release secrets are withheld from untrusted PR jobs.
- [ ] Release images have verifiable provenance, digest-bound SBOMs/scans, and defined finding triage rules.
- [ ] Pull/push rules, signer/provenance policies, and admission are documented with matching allow/deny tests.
- [ ] Pod `securityContext`, Linux privileges, filesystem, SA/RBAC, and cloud identity match actual app needs.
- [ ] NetworkPolicies map to the required flow matrix and CNI enforcement is verified for allowed and denied flows.
- [ ] Secrets are absent from images/build logs; issuance, rotation, and usage scope are verified.
- [ ] Runtime telemetry, audits, and incident playbooks have owners; safe detection and revocation drills exist.
- [ ] Test results record environment, digest/config/policy version, expected/observed, timestamp, owner, status, and limitations.
- [ ] `FAIL`/`INCONCLUSIVE` results follow policy; every exception lists approver, scope, expiry, and review schedule.
- [ ] Post-deployment or architecture changes update threat → requirement → verification → evidence links.

## Conclusion

A useful threat model must lead to **verifiable security actions**. In container security, the complete path is **scenarios and risks → measurable requirements → controls across build/registry/deploy/runtime → positive and negative tests → contextual evidence → remediation or governed residual risk**. Traceability tells teams why a policy exists, which test proves it works, who responds when it fails, and when to re-evaluate. Integrating this loop into SDLC and operations turns container security into a continuously proven property rather than a list of static configs or installed tools.
