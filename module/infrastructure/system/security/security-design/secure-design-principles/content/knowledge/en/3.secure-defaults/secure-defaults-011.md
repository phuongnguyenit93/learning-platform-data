# Preventing Drift Between Defaults and Deployment

## Learning Objectives

After this lesson, you can:

1. Distinguish **secure default**, **security baseline**, desired state, and actual state; recognize *configuration drift* and *security drift*.
2. Trace how a safe default can be altered via environment variables, builds, charts, IaC, deployment actions, and direct runtime edits.
3. Design **security invariants** and per-environment exceptions without accidentally turning exceptions into general defaults.
4. Combine pre-deployment checks, automated policies, live-state observation, and remediation workflows to detect and prevent drift.
5. Assess impacts on trust boundaries, least privilege, defense in depth, and recovery when defaults and deployment environments diverge.

## 1. The Problem: Safe Default Code Does Not Guarantee a Safe Running System

A team designs a document management app with safe defaults:

- New documents are **private**, shared only when explicitly authorized.
- Admin APIs are reachable only from the management network.
- Services run under least-privilege accounts.
- Logs contain no tokens or sensitive payloads.
- Calls to downstream dependencies use encrypted, identity-verified channels.

Yet during production deployment, an old override turns on public documents, a network rule exposes the admin API to the Internet, or the service account is given broad permissions during incident troubleshooting. The source code holds **secure defaults**, yet the live system no longer maintains that protection level.

Divergence can arise from configuration, process, or permissions. This is **drift**: the current running state diverges from the defined, approved state.

> **Core rule:** Security is a property of the **entire deployed system**, not merely of default values in source code, sample files, or architecture diagrams.

Preventing drift requires defining intended values, checking the path from source to runtime, continuously observing live state, and having reliable ways to return the system to a safe state.

## 2. Distinguishing Defaults, Baselines, Desired State, and Actual State

These concepts are frequently conflated, leading teams to check the wrong thing:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Secure default** | Safe value when no extra config is supplied | `DOCUMENT_PUBLIC_BY_DEFAULT=false` |
| **Security baseline** | Minimum organization-approved requirements for a system class | App accounts hold no admin rights; only needed ports open |
| **Desired state** | Specific target state of a deployment, including approved overrides | Production runs 3 replicas, approved public ingress only, separate admin path |
| **Actual/observed state** | True config and behavior at observation time | Ingress exposes extra `/admin` route; Pod runs with higher rights than planned |
| **Drift** | Unauthorized or unmanaged gap between actual state and desired state | Direct manual edits on cluster diverge from approved manifest |

**Not every difference from defaults is drift.** Production may need more replicas than staging, or a feature may be enabled deliberately after risk review. A valid override must be captured in the current **desired state**, with rationale, scope, and verification.

Conversely, if defaults are tightened in a new version while an old overlay file keeps overriding with an insecure value, the system may appear "manifest-synced" while **failing the new security baseline**. Compare three relationships simultaneously:

1. **Baseline ↔ desired state:** does the deployment target meet minimum security requirements?
2. **Desired state ↔ actual state:** does the running system match the approved configuration?
3. **Actual behavior ↔ design assumptions:** even if configs look right, have effective permissions or access paths widened?

### 2.1. Two Types of Drift to Recognize

**Deployment drift** is divergence between declarative config and the live system—such as an engineer manually expanding a service account's privileges in production without updating the config repo.

**Baseline/security drift** is erosion of security standards over time: permission models loosen, new defaults are masked by old overrides, new environments omit a safeguard, or temporary exceptions become permanent. Baseline drift can happen even when deployment tools report "in sync," because the desired state itself is no longer safe.

## 3. Where Do Defaults Get Changed Along the Deployment Path?

A value in source code passes through multiple layers. Inspect **precedence and origin** rather than assuming "no visible override" means the default applies.

```mermaid
flowchart LR
    A["Security requirements<br/>baseline / invariants"]
    B["Defaults in code<br/>and libraries"]
    C["Build / packaged config"]
    D["IaC / charts / overlays<br/>per environment"]
    E["Deployment pipeline<br/>secrets / variables"]
    F["Live runtime<br/>process / network / identity"]
    G["Measurement & observation<br/>effective state"]
    A --> B --> C --> D --> E --> F --> G
    G -. "Detect divergence and remediate" .-> A
```

Common points of change:

| Change Point | Drift Example | Impact |
| --- | --- | --- |
| **Application config** | Safe value in code overridden by env var | Alters default behavior for data creation, auth, or logging |
| **Build artifact** | Image built from unreviewed commit; mutable tag points to newer build | Loses traceability and deployment consistency |
| **IaC, Helm, Kustomize** | Production overlay retains `enableAdminEndpoint: true` | Expands attack surface even after base configs are fixed |
| **CI/CD variables** | Security variable differs between pipeline and cluster | Hard-to-reproduce deployment results |
| **Secret/config store** | Secret value or read permissions altered without review | Risks secret leaks or wrong grants |
| **OS / container** | Pod granted elevated privileges or sensitive mounts | Expands blast radius if process is compromised |
| **Cloud IAM, network, ingress** | Security group opens ports or service role gains permissions | Crosses trust boundaries, opens access paths |
| **Runtime edits** | Directly modifying services, policies, or DB roles during incidents | Desired state and actual state diverge |
| **External dependencies** | Default behavior shifts in managed services, tools, or updates | Controls that once sufficed become inadequate |

Not every layer exists in every product; what matters is **listing your system's exact config sources**, knowing who can modify each, and testing what happens if a source goes missing.

### 3.1. Configuration Precedence Is a Security Decision

Suppose an application layers configs in this order:

```text
Application built-in defaults
      ↓ overridden by
Per-environment config file
      ↓ overridden by
Environment variables / secret store
      ↓ possibly overridden by
CLI flags or runtime mechanisms
```

This order is **illustrative only**; every framework and system has its own rules. Without verifying actual precedence, two engineers reading the same file can predict opposite runtime behaviors.

Moreover, **missing variables** differ from **empty variables**, and the string `"false"` is not boolean `false` in every language. Parse and validate explicitly instead of treating any non-empty string as `true`.

## 4. Using Security Invariants as Guardrails on Overrides

A *security invariant* is a condition **that must hold in every applicable environment**, regardless of deployment details. For a document management service:

- Admin APIs must require valid admin identity and action-level authorization.
- Unshared documents must be inaccessible to other organizations.
- Credentials must never be written to logs.
- Document-processing accounts must never hold platform-wide admin rights.
- Connections carrying sensitive data must be protected per organizational transport policy.
- When permissions cannot be verified, sensitive operations must be denied.

**Invariants differ from operational parameters.** Replica counts, CPU limits, and hostnames naturally vary across environments. By contrast, "the app must not read another tenant's data" must hold on a laptop, in staging, and in production.

A helpful policy table:

| Property | Invariant or Environment-Variable? | Policy |
| --- | --- | --- |
| Documents default to private | **Invariant** | Never allow changing default to public |
| Bypassing data API auth | **Invariant** | Forbidden in environments holding real data |
| Log verbosity | **Conditional** | Dev may be more verbose, yet secrets must never be logged anywhere |
| Public ingress for user API | **Conditional** | Enabled only per routing design with TLS and access controls |
| Admin endpoints | **Invariant on controls** | Never skip auth; restrict access paths per policy |
| Replica count | **Operational parameter** | Scales with load without weakening security controls |
| Service account permissions | **Invariant on least privilege** | Grant only task-required rights, even during incident response |

When an unavoidable exception exists, record **who approved it, its impact, boundaries, expiration, and compensating controls**. Copying a temporary exception into a shared template can silently turn it into a new insecure baseline.

## 5. Practical Example: One Config Variable Breaking a Secure Default

Suppose an app supports `PUBLIC_DOCUMENTS_BY_DEFAULT`. The safe value is `false`. Reading it carelessly can turn it on by accident:

```ts
// Error-prone: the string "false" is truthy in JavaScript.
const publicByDefault = Boolean(process.env.PUBLIC_DOCUMENTS_BY_DEFAULT);
```

When a pipeline sets `PUBLIC_DOCUMENTS_BY_DEFAULT=false`, the variable holds the string `"false"`. `Boolean("false")` evaluates to `true`, creating new documents as public.

The proper approach requires **strict parsing, safe defaults, and rejecting bad configs**:

```ts
function parseBoolean(
  name: string,
  raw: string | undefined,
  secureDefault: boolean
): boolean {
  if (raw === undefined) return secureDefault;
  if (raw === "true") return true;
  if (raw === "false") return false;
  throw new Error("Invalid boolean configuration: " + name);
}

const deploymentEnv = process.env.DEPLOY_ENV ?? "production";
if (!["development", "staging", "production"].includes(deploymentEnv)) {
  throw new Error("Unknown deployment environment");
}

const publicByDefault = parseBoolean(
  "PUBLIC_DOCUMENTS_BY_DEFAULT",
  process.env.PUBLIC_DOCUMENTS_BY_DEFAULT,
  false
);

// Security invariant: never allow enabling this in any environment
// holding user data. This simple example applies across all environments.
if (publicByDefault) {
  throw new Error("Security invariant violated: documents must default to private");
}
```

This is **illustrative code**, not a full production config suite. Alongside startup validation, document-creation policy must be enforced in business or data layers so other paths cannot bypass it. For sensitive rules, **refusing to start when config violates an invariant** is usually safer than quietly activating dangerous behavior.

Defaulting `DEPLOY_ENV` to `production` here also avoids treating missing variables as a permissive dev environment. If a product requires declaring environment explicitly, reject missing values at startup; document the choice in policy.

### 5.1. Distinguishing *Fail Secure* from Needless Full Outages

If only a document-preview subservice is misconfigured, **isolate the preview component** rather than giving it admin rights just to keep it running. Depending on the system, disable previews while keeping authorized document reads working. Never turn a config error into broad permission expansion.

## 6. Deployment Example: Protecting a Container's Defaults

In Kubernetes, a `Deployment` can explicitly declare hardening choices. The abbreviated example below illustrates **runtime-layer conditions**; image names and settings are illustrative only:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: document-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: document-api
  template:
    metadata:
      labels:
        app: document-api
    spec:
      automountServiceAccountToken: false
      containers:
        - name: api
          image: example.invalid/document-api@sha256:<verified-digest>
          ports:
            - containerPort: 8080
          securityContext:
            runAsNonRoot: true
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
            seccompProfile:
              type: RuntimeDefault
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "500m"
              memory: "512Mi"
```

**How to read this example:**

- Do not auto-mount service account tokens when the workload does not call the Kubernetes API; if needed, use a dedicated service account with minimal API permissions.
- Run non-root, block privilege escalation, drop Linux capabilities, and use an appropriate seccomp profile.
- Keep the root filesystem read-only; if the app writes caches or temp files, mount dedicated writable volumes with restricted scopes.
- Pin **verified image digests** to target exact artifacts; replace placeholders before deploying.
- Set resource limits to bound impact if a process is overloaded.

This is **not a complete checklist**. Also address network access, ingress, user authentication, secrets, workload authorization, runtime policies, and behavioral testing. Setting `runAsNonRoot` alone does not prove an image runs cleanly as a non-root UID; test against the real image.

### 6.1. Drift Can Still Happen Despite a Safe Manifest

Suppose the base manifest specifies `automountServiceAccountToken: false`, yet a chart or overlay flips it to `true`. Or post-deploy, a privileged user edits the `Deployment` directly in the cluster.

Two verification steps are needed:

1. **Pre-deployment:** validate the **final rendered manifest after applying overrides**, not just base files. The rendered output must satisfy mandatory policies.
2. **Post-deployment:** read and compare **live running objects** against desired state; distinguish harmless controller-added fields from security-impacting edits.

For example, an autoscaler legitimately adjusts replica counts; expanding RBAC rights or opening public ingress must never be dismissed as "runtime always differs from source files."

## 7. Preventing Drift Across Multiple Layers

Effective drift prevention requires **layered defenses**. Checking only at build time misses manual post-deploy edits. Running periodic scanners alone leaves bad configs live until the next scan.

| Control Layer | How to Apply | Risk Reduced |
| --- | --- | --- |
| **Application defaults** | Safe values, strict parsing/validation, enforce invariants at startup and request handling | Missing vars, wrong types, privilege-expanding configs |
| **Versioned config sources** | Manage IaC, charts, and policies in Git with owners and change reviews | Untraceable configs, silent edits |
| **Rendered manifest checks** | CI evaluates merged base + overlays + variables | Legacy overlays silently disabling baseline |
| **Admission / acceptance policy** | Enforce admission/policy-as-code where resources are created or updated | Deploying invariant-violating configs |
| **Minimal change permissions** | Restrict CI, operator, and service-account write privileges | Direct environment edits, privilege escalation |
| **Continuous runtime reconciliation** | Observe actual state and effective configs against desired state | Post-deployment drift |
| **Behavioral tests** | Access tests, network probes, denial verification | "Manifest looks right" yet safeguards fail in practice |
| **Remediation and auditing** | Alerting, controlled restoration, record changes and risks | Long-lived or recurring drift |

### 7.1. A Single Source of Truth for Desired State

Choose an authoritative management store per config class: Git repos for IaC and policies, secret managers for secrets, and managed IAM/network tooling. Every change should trace back to requester, reviewer, and deployment.

"Single source of truth" does **not** mean putting **all secrets** into Git. Store **secret references**, permission policies, and variable names in Git; keep actual secret values in an access-controlled secret store. Desired state may span specialized systems provided **links and ownership remain explicit**.

### 7.2. Policy-as-Code as a Guardrail

Conceptual policy example for workloads handling sensitive data:

```text
DENY deployment when:
  privileged == true
  OR allowPrivilegeEscalation != false
  OR runAsNonRoot != true
  OR rootFilesystemWritable == true
  OR serviceAccount has unapproved wildcard permissions

DENY ingress when:
  public admin path outside permitted scope

DENY application config when:
  defaultDocumentVisibility == "public"
  OR authorizationFallback == "allow"
```

This is **policy pseudocode**, not syntax for a particular engine. When implementing with a policy-as-code tool, specify exact field paths, resource kinds, allowed exceptions, and missing-field handling. Checking manifests alone is insufficient if APIs or dependencies accept separate config paths.

Share the same core rule set across **CI** and **resource admission points** so privileged actors cannot bypass pipeline checks with direct cluster edits. Define clear behavior if the policy checker itself becomes unavailable, especially for mandatory security rules.

### 7.3. Detecting Drift While the System Runs

Observability must inspect **effective state**, not merely check whether a file contains a line:

- In Kubernetes: compare live cluster objects against rendered declarations; check RBAC, workloads, ingress, and active admission controls.
- In cloud: audit IAM roles, policies, security groups, service configs, and networking against approved baselines.
- In applications: expose status of **non-sensitive security flags**, run self-checks, and test allowed/denied requests—never put secrets into dashboards or logs.
- In data stores: verify live DB grants, per-tenant query scoping, and backup/storage permissions.

Distinguish **human-induced drift** from legitimate updates by autoscalers, controllers, or resource rotation. Otherwise, alert fatigue will cause critical security drift to be ignored.

## 8. End-to-End Example: Drift After Incident Troubleshooting

Suppose a multi-tenant document app has an admin API. By design, it is reachable only on the admin network with strong auth and role checks. During an incident, to diagnose faster, an engineer temporarily opens an Internet ingress and grants extra rights to an ops account.

The original incident is resolved, yet the ingress and extra permissions **are never revoked**. Subsequent app releases deploy normally; unit tests stay green. A month later, an admin-component bug is exploited through that forgotten path.

Analysis:

| Question | Answer |
| --- | --- |
| **What was the safe default?** | Admin API non-public; admin rights tightly scoped |
| **Where did drift happen?** | Runtime ingress and IAM/RBAC edited outside managed workflows |
| **Which boundaries broke?** | Internet → admin zone; ops account → system-wide rights |
| **Why did app tests miss it?** | Unit tests do not reflect live network routing or runtime IAM |
| **Which defenses to add?** | Restrict edit permissions, admission/IAM policies, runtime scanning, drift alerts, exception expiry |
| **Proper remediation?** | Close ingress, revoke temporary rights, inspect logs, verify configs, and check for exploitation signs |

Never assume "the risk is gone" simply because the ingress was closed. While the path stood open, unauthorized access may have occurred—inspect related identity activity and rotate credentials if exposure is plausible.

### 8.1. Designing Time-Bound Emergency Access

When organizations require *break-glass access*, controls should include:

1. Clear emergency purpose and scope; attributable actor identity.
2. Minimal permissions and lifetime; no ownerless shared accounts or keys.
3. Logging, activation alerts, and post-incident revocation.
4. Reconciling runtime against desired state after the incident, checking any relaxed settings.
5. Retaining exception records and evidence for subsequent review.

A controlled exception differs from "manual hotfix left in place" by accountability, expiration, and proof the system returned to its safe state.

## 9. Structuring a Drift Control Loop from Pull Request to Runtime

```mermaid
flowchart TD
    A["Propose config change"]
    B["Check baseline and<br/>security invariants"]
    C{"Any violation?"}
    D["Review / approve time-bound<br/>exception or fix"]
    E["Render final config<br/>and run tests"]
    F{"Meets criteria?"}
    G["Controlled deployment"]
    H["Observe actual state<br/>and test behavior"]
    I{"Drift detected?"}
    J["Triage severity:<br/>isolate / rollback / remediate"]
    K["Record evidence and update<br/>baseline / tests"]
    A --> B --> C
    C -->|"Yes"| D --> B
    C -->|"No"| E --> F
    F -->|"No"| A
    F -->|"Yes"| G --> H --> I
    I -->|"No"| H
    I -->|"Yes"| J --> K --> B
```

**Step 1 — Define standards.** Set invariants from assets and trust boundaries; clarify policies for production, staging, dev, and background tasks.

**Step 2 — Review changes.** Require owners and impact reviews on permission, network, sensitive feature, or KMS edits. Non-security changes must still avoid breaking invariants.

**Step 3 — Validate resulting configuration.** Render all templates/overlays with managed inputs and validate the **final output**. For dynamic configs, add pre-runtime checks.

**Step 4 — Block divergence at deployment.** Apply least-privilege deploy rights and policy enforcement; never treat CI as the only gate.

**Step 5 — Reconcile post-deployment.** Inspect live environments rather than trusting "deploy succeeded." Check objects, permissions, and behavior.

**Step 6 — Remediate safely.** For drift exposing data or admin paths, prioritize containing exposure and incident response per risk. For lower-severity drift, restore desired state via pipelines to keep traceability. Never auto-roll back blindly if the prior version has known flaws or rollback causes data loss.

**Step 7 — Prevent recurrence.** Update policies, tests, and decision records; analyze how the change bypassed existing defenses.

## 10. Choosing a Response Strategy When Drift Is Detected

Avoid applying the exact same reaction to every drift event. Categorize them:

| Situation | Priority | Recommended Response |
| --- | --- | --- |
| Admin ingress exposed publicly against policy | High, risks system exposure | Restrict access, check for compromise indicators, investigate change |
| Service account granted wildcard permissions | High, widens blast radius | Revoke excess rights, check dependent apps, monitor related activity |
| Public-document flag turned on unexpectedly | High, direct confidentiality impact | Block unsafe creation/sharing, identify affected data, restore policy |
| Replicas scaled up legitimately by autoscaler | Not necessarily security drift | Document allowed condition, suppress false alerts |
| Metadata/label discrepancy with no control impact | Low | Sync cleanly without service disruption |
| Updated baseline adds controls an older environment lacks | Risk-dependent | Plan upgrade, track target date and interim controls |

Automated remediation helps when actions are **safe, repeatable, and tested**. However, if a controller continuously overwrites settings owned by another tool, two systems can fight in a loop. Before enabling auto-remediation, clarify ownership, ordering, availability impact, and conflict detection.

### 10.1. Tracking Metrics

Meaningful operational indicators include:

- **Percentage of resources compliant with baseline** within controlled scope.
- **Open security-impacting drift count** by severity.
- **Mean time to detect** and **time to remediate** dangerous drift.
- **Expired exceptions** still open and exceptions copied across environments.
- **Deployments blocked by policy**, categorized by cause to distinguish helpful blocks from misconfigured rules.
- **Percentage of functional paths behaviorally tested**, such as cross-tenant access checks, rather than merely counting files containing policies.

Metrics need clear scope, cadence, and owners. "100% valid manifests" does not prove "100% protected data" if runtime permissions and behaviors go untested.

## 11. Practice Exercise: Investigating Drift Between Source and Production

A team deploys a document storage app. Collected evidence shows:

```text
SECURITY BASELINE:
- default_document_visibility = private
- admin_endpoint_public = false
- document_worker_role = read:assigned_document, write:preview

APP DEFAULTS:
- default_document_visibility = private
- admin_endpoint_public = false

RENDERED PRODUCTION CONFIG:
- default_document_visibility = private
- admin_endpoint_public = false

OBSERVED PRODUCTION:
- default_document_visibility = public
- admin_endpoint_public = true
- document_worker_role = document:*

CHANGE HISTORY:
- Edited runtime directly to troubleshoot an incident 3 weeks ago
- No pull request or active exception record exists
```

**Tasks:**

1. Identify the three specific drifts, their evidence sources, and violated invariants.
2. State affected trust boundaries and assets at risk of disclosure or tampering.
3. Propose an ordered response to reduce exposure, check impact, and restore configuration.
4. Explain why app default checks and rendered manifest checks could still pass green.
5. Propose one control gate per stage: pull request, deployment apply, and post-deployment.
6. Write one test scenario that detects at least one of those drifts early.

### Solution Guidance

The three drifts are: default document visibility switched to public, admin API exposed beyond intended scope, and worker role widened to wildcard. App defaults, rendered manifests, and baseline all look safe, yet **actual state** was modified post-deployment.

Investigation must pinpoint **when edits occurred, which identity made them, what data was created or accessed during the drift window**, and whether exploitation happened. Actions include blocking unintended public document creation/sharing, closing admin access, narrowing worker rights, and auditing logs. Then re-sync desired state through official managed pipelines. On the control plane, add tighter edit permissions, admission/policy enforcement, drift monitoring, and alerts on sensitive edits.

**Sample test criterion:** post-deploy, create a new document as a standard user and verify a user in another tenant cannot read it; probe admin access from outside permitted networks; verify effective worker rights include only task-aligned actions. Run tests in authorized test environments or per approved safe production-testing plans.

## 12. Pre- and Post-Deployment Checklist

### Pre-Deployment

- [ ] Security baseline, invariants, and active exceptions are known.
- [ ] All config sources and their **effective precedence** are listed.
- [ ] Defaults are safe; missing or mistyped values never expand privileges.
- [ ] **Rendered manifests** and final per-environment configs are validated.
- [ ] User, service-account, network, admin-endpoint, and secret permissions are checked.
- [ ] Policies verify critical security invariants, including missing-config cases.
- [ ] Builds, images, and configs trace cleanly to reviewed commits/versions.
- [ ] Security edits have accountable owners, reviews, and test evidence.

### Post-Deployment and Operations

- [ ] Actual state is reconciled against desired state, separating valid differences from drift.
- [ ] Live behavior is tested for unauthorized access, data scoping, and admin paths.
- [ ] Out-of-pipeline edits, wildcard grants, and unexpected new ports/paths are detected.
- [ ] Non-sensitive security flags are monitored without exposing secrets.
- [ ] Temporary exceptions track expiration, approvals, and compensating controls.
- [ ] Playbooks exist to contain exposure, investigate, and restore safely when drift occurs.
- [ ] Post-incident, baselines/policies and tests are updated to prevent recurrence.

## 13. Self-Assessment Questions

1. Why is a correct default config file insufficient to claim production is safe?
2. How do deployment drift and security baseline drift differ? Can both happen at once?
3. Why validate manifests after rendering rather than only checking base files?
4. If policy blocks bad configs in CI, why is runtime verification still needed?
5. Why do emergency break-glass exceptions need expiration and revocation paths?
6. When observing a "divergent" config created by an autoscaler, how should you evaluate it?
7. In a multi-tenant system, what behavioral test reveals a weakened default access policy?
8. When should drift be auto-remediated, and when should you investigate before rolling back?

**Remember:** **Secure defaults hold value only when controls remain intact after every configuration and deployment step.** Preventing drift demands architectural guardrails via security invariants, controlled desired-state management, final-config checks, live-state observation, behavioral testing, and safe remediation. That sustains least privilege, secure defaults, defense in depth, and attack-surface reduction from design through operations.