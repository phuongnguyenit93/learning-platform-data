# Configuration Remediation: Fixing Misconfigurations and Proving Security Controls Are Effective

## 1. Opening scenario: is editing YAML enough to assure security?

A Java/Spring Boot learning platform operations team discovers that the score-export service's management endpoint is exposed to the Internet. Developers edit `application-prod.yml` to expose only the health endpoint, open a pull request, and merge it cleanly. The dashboard reports "configuration issue resolved."

Yet one replica still loads settings supplied by an old environment variable; in another region, an ingress rule still routes the management path; and a Helm release runs an un-upgraded template. Even though the YAML file changed, the endpoint remains reachable via certain paths.

**This is not complete configuration remediation.** Editing a file creates only *change intent*. You must prove the new configuration was released, deployed to every target, is **effective at runtime**, is not overridden by another source, and actually satisfies the security requirement. Afterward, monitor so the defect does not recur.

Within the **Configuration assurance** chapter of the **SECURITY_SECURITY_ASSURANCE** module, **configuration remediation** is the controlled process of identifying, prioritizing, fixing, verifying, and sustaining system settings in alignment with baselines, security requirements, and risk decisions. It links **risk → security requirement → configuration control → finding → change → runtime evidence → closure → continuous monitoring**.

### Learning objectives

After this lesson, you can:

1. Distinguish misconfigurations, drift, policy exceptions, and code vulnerabilities; accurately identify *desired*, *applied*, and *effective* states.
2. Intake and prioritize configuration findings by real impact, exposure, threat scenario, and configuration source.
3. Analyze root causes, precedence/override order, and blast radius before editing settings.
4. Plan remediations across Java/Spring Boot, containers, Kubernetes, cloud infrastructure, networking, identity, TLS, and logging.
5. Use Infrastructure as Code (IaC), GitOps, and policy as code to put changes into authoritative sources and prevent drift.
6. Design pre-deployment checks, canary/rollouts, and controlled rollbacks or roll-forwards.
7. Verify actual configurations using both state inspections and security behavioral tests.
8. Construct assurance claims, evidence packages, retest criteria, and residual risk management.

## 2. Definition and scope of configuration remediation

A **security misconfiguration** occurs when one or more software, service, infrastructure, or environment settings fail to satisfy applicable security requirements. Examples include:

- Exposing debug/management endpoints beyond needed scope.
- Services with CORS or CSRF policies mismatched to authentication mechanisms.
- Pods/containers running with unnecessary privileges.
- Storage buckets or object policies permitting overly broad access.
- Cloud IAM roles holding privileges beyond their duties.
- Network rules opening ingress/egress outside approved scope.
- TLS clients skipping certificate/hostname verification.
- Logging configurations capturing tokens, secrets, or learner personal data.
- Audit logs disabled or missing attributes needed for traceability.

Configuration remediation aims to **restore controls to an acceptable state, verify their effectiveness, and sustain that state**. Fixes may target configuration files, environment variables, secrets managers, Kubernetes resources, cloud IAM, gateways, application runtimes, or operational processes.

### Not every deviation from a baseline is a defect

A deviation may be:

1. **Confirmed misconfiguration:** violates an applicable requirement with supporting evidence.
2. **Drift:** actual configuration diverges from the authoritative source without necessarily creating a vulnerability.
3. **Authorized exception:** differs from baseline yet is approved for a defined scope, duration, and compensating controls.
4. **Intentional alternate design:** architecture differs from the sample baseline yet satisfies the security objective via an equivalent control.
5. **False positive / inaccurate inventory:** scanner misinterprets version, scope, or actual configuration mechanics.
6. **Unknown:** insufficient evidence; requires investigation rather than assuming safe.

**A baseline is not an end in itself**; the goal is meeting justified, evidence-backed security requirements. Baselines standardize settings, yet require versioning and review whenever technologies, threat models, or scopes evolve.

## 3. Three state layers: desired, applied, and actually effective

This is the core distinction of configuration assurance.

| Layer | Question | Example | Limitations |
|---|---|---|---|
| **Desired configuration** | What is the intended policy/declaration? | Git contains Helm values requiring `allowPrivilegeEscalation: false` | Does not prove production pods use those values |
| **Applied / deployed configuration** | Has the change been pushed to the environment? | Deployment/Pod spec reflects the new securityContext | An older version may still run; webhooks may mutate specs |
| **Effective runtime behavior** | Does the control actually restrict behavior as required? | Process cannot escalate privileges and unauthorized actions are denied | Enforcement must be tested within scope, not read off YAML alone |

From these three states, distinct assurance claims can be established:

- **CLM-D:** declarative sources align with the baseline.
- **CLM-A:** all in-scope targets received the right configuration.
- **CLM-E:** controls are enforced by runtime/platform per criteria.
- **CLM-M:** monitoring detects or prevents regressions.

Only when evidence supports all required claims can a finding be closed within scope.

### Multi-layer configuration example

```mermaid
flowchart TD
    R["Risk / security requirement"] --> B["Approved baseline"]
    B --> G["Git / IaC / Helm / application config"]
    G --> CI["Validation + policy checks + approvals"]
    CI --> CD["Deployment / controller / release"]
    CD --> ACT["Observed resources / runtime state"]
    ACT --> TEST["Security behavior tests"]
    TEST --> E{"Control meets acceptance criteria?"}
    E -->|Yes| V["Evidence + verified closure"]
    E -->|No| F["Finding / remediation / escalation"]
    F --> G
    V --> MON["Continuous drift and risk monitoring"]
    MON --> ACT
```

Never treat a successful `helm upgrade` or `terraform apply` as proof that a security control is verified. They are deployment process evidence, **not substitutes for runtime inspection and behavioral testing where needed**.

## 4. Configuration sources and why discrepancies happen

Modern applications layer multiple configuration sources; differences at any layer can alter the effective value.

| Source | Example | Risk to examine |
|---|---|---|
| Source repository | `application.yml`, policy files | Merged values might not match running values |
| Build artifact/image | Config baked into JAR/container | Stale build or cached image |
| Environment variables | Per-environment configs, feature flags | Ungoverned overrides or cross-replica divergence |
| Command-line arguments | Application startup flags | Higher precedence than default configs |
| Secret/config stores | Secret manager, ConfigMap, Vault | Rotation, permissions, caching, and stale data |
| Deployment templates | Helm/Kustomize/Kubernetes manifests | Values overrides, differing namespaces and chart versions |
| Admission/mutating controllers | Pod security or injected sidecars | Post-admission config differs from templates |
| Host/network policies | Firewalls, node settings, CNI policies | Controls live outside application manifests |
| Cloud management plane | IAM, bucket policies, managed services | Console hotfixes or out-of-IaC drift |
| Runtime feature flags | Hot-reloaded runtime configs | Changes without redeploy, hard to trace |
| Gateway/ingress/service mesh | Routes, headers, mTLS, auth policies | Inconsistent enforcement or bypass paths |

### 4.1. Configuration precedence order

In Spring Boot, property source precedence and override behavior vary across versions, source types, and startup mechanisms. Therefore, **never infer exact precedence from a single file**. Consult documentation for the running version, inspect process startup configs, and safely observe actual runtime values.

For instance, a developer updates `management.endpoints.web.exposure.include` in `application-prod.yml`, yet in production an environment variable or command-line argument can still override it. Source code diffs alone cannot rule this out.

### 4.2. Configurations distributed across environments

A finding may exist in production region A while absent in staging or production region B. Identify at minimum:

**Service → environment → cluster/account/region → namespace → workload/instance → configuration version → policy baseline.**

Omitting one dimension risks closing a finding after fixing only one replica or one cloud account.

## 5. Configuration baseline and acceptance criteria

A **security configuration baseline** is an approved set of configurations and controls for an asset group within a defined scope. Baselines draw on organizational standards, architecture, and references such as CIS Benchmarks, NIST controls, vendor hardening guides, or internal standards.

### What a good baseline requires

1. **Identifier and version:** clarifies which policy/baseline applies.
2. **Asset class:** web/API app, database, worker, Kubernetes node, storage, IAM, etc.
3. **Environment:** production and test may differ, yet controls cannot be dropped arbitrarily.
4. **Security objective:** which risk the control mitigates.
5. **Measurable criterion:** value or behavior to verify.
6. **Ownership:** team accountable for maintenance and exceptions.
7. **Verification method:** static policies, runtime inspections, dynamic negative tests, audit evidence.
8. **Exception process:** who may authorize deviations and under what conditions.

### Baseline matrix example

| Baseline ID | Asset | Requirement | Observable criteria | Evidence |
|---|---|---|---|---|
| CFG-API-01 | Spring Boot production | Do not expose sensitive management endpoints outside admin boundaries | Only approved endpoints reachable by authorized actors/networks | Actual config + route inspection + HTTP negative tests |
| CFG-CON-02 | Container workload | No privilege escalation without approved justification | Effective securityContext/policies match and workload runs normally | Pod spec + admission + runtime checks |
| CFG-NET-03 | Export worker | Egress restricted to required destinations | Connections outside allowlist denied per policy | CNI/network policies + egress tests |
| CFG-IAM-04 | Service account | Least privilege on object storage | Read/write limited to granted prefix; denied out of scope | Effective IAM permissions + negative tests |
| CFG-TLS-05 | External API client | Certificates/hostnames verified properly | Untrusted certs or mismatched hostnames rejected | Client config + TLS negative tests |
| CFG-LOG-06 | API/worker | No raw tokens or exam results logged beyond policy | Logs/traces contain no sensitive test data | Redaction tests + logging config |
| CFG-AUD-07 | Critical systems | Appropriate audit events with retention | Sensitive action events capture identity, action, result per policy | Audit tests + storage/retention settings |

### Never copy baselines blindly

An app calling a database over the network needs an egress rule, while a queue-only batch worker may need no Internet route. Mechanically imposing "deny all" without mapping legitimate connectivity can take down the app, break monitoring, or force an insecure rollback.

## 6. From finding to blast radius

Configuration findings may surface from:

- Cloud Security Posture Management (CSPM) or inventory scanners.
- Kubernetes policy/admission audits and cluster configuration checks.
- SAST/secret scanning or policy-as-code checks.
- Pentests, architecture reviews, audits, or vulnerability management.
- Runtime telemetry: accessed debug endpoints, public buckets, anomalous privilege changes.
- Incident investigations or documented manual inspections.

### 6.1. Key triage questions

| Question | Evidence |
|---|---|
| Which configuration does the finding affect? | Rule, resource ID, path, property, value |
| Does it apply to the target environment? | Project/account, region, namespace, service, instance |
| What is the effective value? | Runtime/API/cloud control-plane inspection |
| Which baseline/requirement is violated? | Requirement ID, policy version, threat model |
| Who can reach the feature/resource? | Network paths, auth/roles, identities, access logs |
| What are the data and business impacts? | Asset classification, tenant/data flows |
| Is a valid exception in place? | Approval, scope, expiry, compensating controls |
| Where did the discrepancy originate? | Git/IaC/console/env/secrets/chart overrides |
| How many targets share this pattern? | Inventory by template, account, cluster, release |
| What outage risk does remediation carry? | Dependency map, traffic, availability constraints |

### 6.2. Distinguishing severity and remediation priority

An "open port" finding requires knowing where the port lives, network reachability, authentication, and data sensitivity. A container missing a template setting does not by itself prove exploitability; conversely, a wildcard cloud IAM role can compromise an entire account if credentials leak.

Prioritize by **risk = threat/exploitability/exposure + impact + effective controls + uncertainty**, not merely violation counts or scanner labels. If real data exposure, leaked tokens, or signs of compromise appear, escalate to incident response rather than waiting in a normal remediation backlog.

## 7. Configuration remediation workflow

```mermaid
flowchart TD
    A["Finding / drift / incident evidence"] --> B["Validate scope, requirement and actual state"]
    B --> C["Prioritize risk; assign service and risk owner"]
    C --> D{"Urgent exposure / incident signs?"}
    D -->|Yes| E["Containment + incident escalation"]
    D -->|No| F["Root cause + source-of-truth + blast radius"]
    E --> F
    F --> G["Design change + security acceptance criteria"]
    G --> H["IaC/GitOps/config PR + review + tests"]
    H --> I["Controlled rollout + monitoring"]
    I --> J["Observed state + effective behavior verification"]
    J --> K{"Requirements met across scope?"}
    K -->|No| L["Rework / exception / rollback decision"]
    L --> F
    K -->|Yes| M["Evidence, retest, verified closure"]
    M --> N["Continuous drift detection and reassessment"]
```

### Step 1 — Validate scope and actual/effective state

Never alter configurations solely from an unverified scanner screenshot. Reconcile asset, environment, policy version, loaded values, and behavior within the exact scope.

### Step 2 — Triage and containment

If a resource is exposed publicly or credentials risk leakage, reduce exposure immediately within authority, log the change, and verify effectiveness. Coordinate with incident response if compromise indicators exist.

### Step 3 — Analyze root cause and blast radius

Determine why the setting was wrong: missing baseline, bad template, parameter override, console edit, overly broad rights, unreconciled controller, missing tests, or expired exception. Locate all workloads/regions/accounts sharing the source.

### Step 4 — Define target state and acceptance criteria

Do not just write "secure config." Specify the new value/policy and behaviors that must be **allowed** or **denied**, along with owners and expected evidence.

### Step 5 — Fix authoritative source with controlled change

Prefer updating Git/IaC/GitOps or the organization-recognized configuration source through review/CI. If an urgent runtime hotfix is necessary, reconcile back into the authoritative source so controllers do not overwrite it or reintroduce drift.

### Step 6 — Test compatibility and deploy

Verify config syntax/schemas, policy-as-code, integration, negative auth/security tests, routing, and functional tests. Roll out via canary/rolling strategies where appropriate, with stop conditions and recovery plans.

### Step 7 — Verify effectiveness

Reconcile declared vs. observed state, inspect exact instances, and test protected behaviors including alternate paths. Never close a finding simply because apply succeeded.

### Step 8 — Retain evidence, retest, and monitor

Link changes, policy versions, resource identities, rollouts, runtime observations, and tests. Close against acceptance criteria; continue monitoring drift, threat model shifts, and expiring exceptions.

## 8. Root cause analysis for misconfigurations

### 8.1. Common root causes

| Root cause category | Example | Systemic improvement |
|---|---|---|
| **Out-of-band manual changes** | Editing firewalls/cloud roles in console | IaC/GitOps, drift alerts, break-glass workflow |
| **Insecure template defaults** | Chart allows privileged pods | Hardened defaults, policy checks |
| **Config precedence/overrides** | Env var overrides updated YAML | Runtime effective config inventory |
| **Environment divergence** | Production has ingress absent in staging | Environment diffs, safe production checks |
| **Unclear privilege inheritance** | IAM policies attached directly and via groups/roles | Effective permission evaluation |
| **Missing policies on alternate paths** | Gateway blocks while direct service port stays open | End-to-end trust-boundary review |
| **Expired exceptions** | Temporary network rule persists for months | Expiring exceptions + alerts |
| **Missing ownership** | Shared config lacks accountable owner | RACI, resource owner tags |
| **Stale inventory data** | Scanner sees only pre-rollout deployment | Refresh collection and timestamps |
| **Rollback reintroducing defects** | Older Helm chart redeployed | Versioned baselines, admission guardrails |

### 8.2. Root cause goes beyond one YAML line

Suppose you find `management.endpoints.web.exposure.include: "*"`. The issue is not just the `*`. Ask:

1. Why was that property enabled: debugging, monitoring, or legacy template defaults?
2. Are management endpoints on a separate port/network, protected by Spring Security, and routed via gateway?
3. Are there overrides from environment variables, profiles, or command-line args?
4. Which endpoints are actually enabled/exposed, and do they expose sensitive data or operations?
5. Is endpoint management policy standardized across other services?
6. Which CI/review gate should have caught the change?

Sustainable remediation typically combines **setting update + access-path protection + access testing + policy gates + monitoring**, not merely editing characters in a file.

## 9. Designing safe remediation before deployment

### 9.1. Required elements of a change plan

- Finding ID, asset, service owner, baseline ID, and version.
- Expected/observed configuration and root cause.
- Target configuration and rationale linked to security requirements.
- List of affected environments/accounts/regions/namespaces/replicas.
- Dependent services and legitimate connections to preserve.
- Policy checks, negative security tests, and positive functional tests.
- Rollout window, maintenance constraints, canary/rollback/roll-forward plans.
- Monitoring, alerts, and on-call responder for change incidents.
- Retest criteria, evidence artifacts, and approvers.

### 9.2. Checking for unintended impacts

| Change | Potential side effect | Required tests |
|---|---|---|
| Restricting ingress | Health probes, gateways, partner callbacks blocked | Allowed/denied network paths |
| Restricting egress | DNS, queues, databases, telemetry, cert checks disrupted | Egress matrix + app integration |
| Reducing IAM permissions | App cannot read/write objects within valid scope | Positive + negative IAM tests |
| Enforcing stricter TLS/mTLS | Legacy clients lack CAs, SNI, or cert rotation | Handshake, rotation, failure tests |
| Disabling debug endpoints | Monitoring/ops tools rely on an endpoint | Health/metrics exposure tests |
| Disabling permissive CORS | Valid web clients hit cross-origin errors | Browser origin tests + server auth checks |
| Adding non-root/read-only FS | App needs temp writes or privileged port binding | Startup + volume/temp integration |
| Enabling audit logging | Cost/load spikes, PII logged inadvertently | Security events + redaction + resource usage |

A strict security configuration that breaks operations risks hasty rollback. Design for **both security requirements and operability**, reducing pressure to revert to unsafe settings.

## 10. Example 1 — Spring Boot management endpoint exposure

### 10.1. Hypothetical finding

`result-service` runs Spring Boot in production. The team discovers certain Actuator/management endpoints are reachable via an Internet path outside approved policy. Verify Spring Boot version, active endpoints, management port/binding, ingress, and actual Spring Security filter chains before deciding.

### 10.2. Illustrative target configuration

```yaml
# application-prod.yml — illustrative; verify Spring Boot version and actual topology.
management:
  endpoints:
    web:
      exposure:
        include: "health,info"
  endpoint:
    health:
      show-details: "never"
```

This example only restricts web-exposed endpoints via the relevant config property. **Never assume every `health`/`info` endpoint is always safe to expose publicly.** Depending on content and security requirements, authentication, network restrictions, or a dedicated management port/interface may be needed. Effective values must be evaluated alongside profiles, overrides, and routes.

### 10.3. Other controls to examine

- Does the gateway/ingress expose a public route to the management port?
- Is the SecurityFilterChain protecting management requests loaded?
- Are separate health liveness/readiness probes configured for the orchestrator and monitoring?
- Does `info` publish sensitive build metadata or internal details?
- Do dependencies or custom extensions register extra actuator endpoints?
- Are management endpoints reachable on a direct service port separate from public routes?
- Do environment variables alter exposure at runtime?

### 10.4. Negative tests must verify reachability

In an authorized environment, verify callers outside admin networks/roles cannot use sensitive endpoints. Never define acceptance criteria solely as "`/actuator/env` returns 404"; depending on Spring Boot, endpoints may be blocked by policy returning 401/403 or left unexposed. The real criterion is that **sensitive endpoints are neither disclosed nor executable outside scope**, while valid probes keep working.

### 10.5. Evidence to collect

| Evidence | Supports |
|---|---|
| Approved baseline/ADR | Allowed endpoints, actors, and networks |
| Git/PR/CI run | Changed config values and review |
| Deployment/environment inventory | Effective profiles and config sources |
| Runtime route/management config | Endpoints actually present and exposed |
| Authorized HTTP tests | No unauthorized access; allowed probes pass |
| Audit/access records | In-scope access path checks, no logged secrets |

## 11. Example 2 — Kubernetes container securityContext

### 11.1. Finding and security objective

A `report-worker` runs with higher privileges than necessary and permits privilege escalation. Platform sets the objective to run the worker with least container privilege, without relying on root or write access to the root filesystem.

### 11.2. Illustrative YAML fragment

```yaml
# Pod container fragment sample; not a complete manifest.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: report-worker
  namespace: learning
spec:
  replicas: 2
  selector:
    matchLabels:
      app: report-worker
  template:
    metadata:
      labels:
        app: report-worker
    spec:
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: report-worker
          image: registry.example.org/learning/report-worker@sha256:<approved-digest>
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: temp
              mountPath: /tmp
      volumes:
        - name: temp
          emptyDir:
            sizeLimit: 256Mi
```

The `<approved-digest>` **placeholder** must be replaced before deploying; the sample omits resource limits, readiness, `serviceAccountName`, network policies, and other architecture-required fields. `emptyDir.sizeLimit` and filesystem write permissions must be tested for actual compatibility; never assume size limits are strictly enforced under every situation or filesystem.

### 11.3. Subtle issues

1. **Pod-level or container-level policy?** Some fields sit at Pod level, others at container level; overrides behave differently.
2. **Init containers and sidecars:** checking only the main container misses auxiliary containers.
3. **Admission controls:** Pod Security Admission, validating/mutating webhooks, and policy engines can reject or mutate resources.
4. **Runtime support:** `RuntimeDefault` depends on runtime/node OS and platform capabilities.
5. **Host-level permissions:** networks/IAM/host mounts can still introduce risk outside `securityContext`.
6. **Application compatibility:** Java or native libraries may need file writes, temp files, or a dropped capability.

### 11.4. Verification

```bash
# Read-only commands against an authorized cluster.
kubectl -n learning get deployment report-worker -o yaml
kubectl -n learning get pods -l app=report-worker -o wide

# Inspect pod names, status, and running container image IDs.
kubectl -n learning get pods -l app=report-worker \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{range .status.containerStatuses[*]}{.name}{" "}{.imageID}{";"}{end}{"\n"}{end}'
```

These commands show declared specs and status, **not proof that every runtime property is enforced**. For sensitive requirements, run policy/admission tests, appropriate runtime inspections, and negative tests in authorized environments; never run arbitrary escape attempts or potentially disruptive actions in production.

## 12. Example 3 — NetworkPolicy and worker egress

### 12.1. Problem statement

`document-import-worker` must call a trusted data ingestion service and several internal services. If pods can make arbitrary outbound calls to the Internet or management networks, SSRF and data exfiltration risks increase.

**Security objective:** egress is restricted to valid destinations/protocols; paths to unauthorized services are blocked; required dependencies keep working.

### 12.2. Sample NetworkPolicy: default deny egress

```yaml
# Default-deny egress for pods in namespace learning.
# Sample declares policy; effectiveness depends on CNI and other policies.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress
  namespace: learning
spec:
  podSelector: {}
  policyTypes:
    - Egress
```

This NetworkPolicy selects all pods in the namespace and isolates egress, **provided the network plugin enforces NetworkPolicy**. In Kubernetes, multiple NetworkPolicies combine as the union of allowed traffic, with no deny-over-allow ordering like traditional firewalls. Therefore, **a default-deny policy can be widened by another policy permitting egress**.

Never apply this sample to production without reviewing DNS, DB, queues, metrics, NTP, or other required services. After default deny, add **allow policies** permitting only necessary paths, and run application negative/positive tests.

### 12.3. Difference between network policies and SSRF controls

Egress policies can block connections to certain networks, yet do not replace URL validation, DNS/redirect handling, request timeouts, payload limits, or HTTP client privileges. For services requiring outbound domain-based Internet access, standard Kubernetes NetworkPolicy operates primarily on IPs/CIDRs and labels rather than providing universal FQDN allowlists; some CNIs offer proprietary extensions requiring separate evaluation.

### 12.4. Testing against security invariants

- Worker still reaches valid DB/queue/storage endpoints.
- Connections to simulated unauthorized destinations are denied.
- Direct egress, proxies, and sidecar paths are appropriately checked.
- DNS, redirects, and metadata endpoint restrictions match the threat model.
- New pods scaled up by autoscaling inherit identical policies.
- All in-scope namespaces/clusters/regions are reconciled.

When verifying, use **controlled mock test servers and destinations** rather than probing real out-of-scope internal endpoints or generating disruptive traffic.

## 13. Example 4 — Cloud IAM and object storage permissions

### 13.1. Finding

`report-worker` needs to write per-tenant PDF files to object storage. However, its workload identity grants read/delete permissions across all objects in multiple buckets, or the bucket policy unexpectedly allows public read.

**Security objective:** an instance of the worker is allowed to perform only required actions on appropriate resources; files holding learner data must never be accessed by anonymous actors or other tenants.

### 13.2. Analyzing permission scope

| Permission element | Question |
|---|---|
| **Principal** | Which workload service account or cloud role is actually used? |
| **Actions** | Does it need only upload, or read, list, delete, or IAM admin rights? |
| **Resources** | Which buckets, prefixes, objects/tags/conditions are permitted? |
| **Conditions** | Are there tenant, encryption, network, identity, or session constraints? |
| **Inheritance** | How do roles/groups/trust policies/bucket policies/org policies combine? |
| **Runtime identity** | Which identity does the live pod assume when calling cloud APIs? |
| **Alternatives** | Do other workloads or signed URLs bypass permission checks? |
| **Credentials** | Are unnecessary static keys sitting in images or environment variables? |

Cloud IAM involves multiple policy layers, deny rules, resource-based policies, boundaries, and parent organization controls. **A single allow statement in source code is insufficient to infer effective permissions.** Evaluate by provider, service, identity, and runtime state.

### 13.3. Remediation targets

1. Use appropriate workload identities, avoiding static credentials where infrastructure supports it.
2. Grant only necessary actions and resources; separate producer/consumer/downloader identities when privileges differ.
3. Protect storage with policies blocking public exposure per requirement.
4. Enforce object tenant/ownership constraints and lifecycles at the application layer.
5. Independently verify permissions across upload paths, download paths, and signed links.
6. Record IaC, PRs, approvals, and runtime evaluation results; never edit policies solely in the cloud console.

### 13.4. Positive and negative tests

| Identity | Action | Expected |
|---|---|---|
| Tenant A export worker | Write object under approved prefix | Allow per policy |
| Tenant A export worker | Delete tenant B object | Deny |
| Anonymous caller | Download score report from private bucket | Deny |
| Logged-in user from different tenant | Download tenant B report via app | Deny |
| Unrelated service needing no storage | Read output bucket | Deny |
| Authorized download flow | Fetch authorized file before link expires | Allow within lifetime |
| Expired token or signed URL | Download file using old URL | Deny per contract |

Use synthetic objects/data and staging resources only; never read or export real files to validate policy. For IAM, negative tests must run under the **actual identity used by the workload**, not an admin operator in the console.

## 14. Example 5 — TLS, CORS, CSRF, and authentication policies

Application security misconfigurations rarely yield to a single YAML line; evaluate flows and threat models.

### 14.1. TLS validation

An HTTP client using a custom `TrustManager` or `HostnameVerifier` that accepts all certificates is a serious issue. The goal is proving server identity is verified and connections use only policy-compliant TLS protocols/ciphers.

Required tests:

- Connections to servers with valid approved certificates succeed.
- Untrusted certificates are rejected.
- Hostname mismatches are rejected.
- Client certificates/mTLS are enforced if required by architecture.
- CA bundle/truststore rotation causes no unacceptable outages.
- Profile/test-only configs do not accidentally leak into production.

Never "fix" TLS errors by disabling certificate validation or permitting weak protocols without approval. If a partner uses a broken certificate, fix trust/certificate lifecycles or document a conditional risk decision.

### 14.2. CORS is a browser policy, not backend authorization

For example, `@CrossOrigin(origins = "*")` or a gateway returning broad `Access-Control-Allow-Origin` headers may be a finding in an API handling PII. Evaluate:

- Is the API public or serving tenant data?
- Do browsers automatically attach cookies/sessions or credentials?
- Which origins are permitted to read responses per business requirements?
- Does the endpoint still enforce server-side authorization?
- Do app, gateway, and CDN emit consistent headers?

**CORS does not replace authentication/authorization.** Non-browser clients are not constrained by browser same-origin policy in the same way; backends must still verify permissions.

### 14.3. CSRF depends on credential flow

`csrf.disable()` in Spring Security is neither automatically safe nor automatically a vulnerability. If browsers automatically attach cookies/sessions or HTTP Basic credentials on state-changing requests, assess CSRF under the threat model. For APIs using only client-supplied bearer tokens in headers and accepting no ambient credentials, CSRF considerations differ; verify those assumptions.

### 14.4. Authentication and authorization

Configuration fixes such as updating `issuer-uri`, `audience`, trust keys, session TTL, or role mappings require testing both:

- Valid tokens with right issuer/audience and scopes are accepted per policy.
- Tokens with bad signatures, issuers, audiences, or expired lifetimes are rejected.
- Authenticated callers lacking object/tenant permissions remain blocked.
- Admin/debug, batch, and async worker paths enforce appropriate checks.
- Revoked permissions behave per revocation policy.

**A valid JWT proves identity/scopes verified by the token verifier—not that the caller holds rights to every resource.** Auth config changes do not fix BOLA/BFLA/BOPLA if application logic is missing.

## 15. Example 6 — Logging, auditing, and protecting secrets

### 15.1. Logging configuration

Developers enable verbose request logging to debug exports. When production inherits the config, logs may capture `Authorization` headers, cookies, signed URLs, learner data, or sensitive fields.

Proper remediation requires:

1. Identifying all logging filters, interceptors, agents, and proxies actually capturing requests/responses.
2. Designing data minimization, redaction/masking, access permissions, and retention.
3. Testing across all environments, including job/worker error paths.
4. Running negative tests with easily recognizable synthetic secret patterns.
5. Verifying log/trace/metric exporters do not open separate leakage paths.
6. Preserving necessary security audit events; never solve the problem by disabling all logging.

### 15.2. Audit logging does not automatically prove security

Flipping a cloud audit setting to `enabled` is insufficient if logs miss target sources, lack integrity-protected storage, or expire too soon. Confirm:

- Which security events must record actor, action, outcome, timestamp, and target?
- Can the organization detect privilege, policy, or IAM changes?
- Are logs protected against unauthorized modification/deletion?
- Are delivery latency, forwarding failures, and alerting monitored?
- Do logs capture personal data beyond intended scope?

### 15.3. Secrets remediation

If a configuration file or image contains a password/API key, distinguish **migrating secret storage** from **handling an exposed secret**.

- Move secrets into a proper secrets manager/workload identity mechanism.
- Revoke or rotate exposed credentials per risk and policy.
- Verify the old secret is no longer valid, including across older deployments.
- Identify everywhere the secret appeared: Git history, CI logs, container layers, monitoring, tickets.
- Adjust secret store IAM and workload rights; avoid exposing all secrets into the environment unnecessarily.
- Test rotation, restarts/reloads, cache TTLs, and rollback strategies.

**Placing credentials in a Kubernetes Secret does not guarantee absolute protection.** Examine RBAC, encryption-at-rest config, control-plane access, pod env/volume exposure, auditing, and lifecycle. A secret store is one part of security design, not a replacement for least privilege.

## 16. Source of truth: IaC, GitOps, and configuration lifecycle

A manual edit may fix an incident immediately yet diverge from the declarative source. **Source of truth** must be clearly defined; otherwise the next reconciliation may reintroduce the flawed configuration.

### 16.1. IaC and GitOps

| Concept | Meaning in remediation |
|---|---|
| **Infrastructure as Code (IaC)** | Managing resources/configs declaratively with versioning and review |
| **GitOps** | Automatically reconciling actual state toward Git/policy-managed desired state |
| **Policy as Code** | Expressing guardrails as machine-checkable rules |
| **Drift detection** | Detecting when actual state differs from approved source/baseline |
| **Drift reconciliation** | Reverting to authoritative source or updating source after valid decisions |
| **Break-glass change** | Audited emergency change with elevated privileges requiring post-incident reconciliation |

### 16.2. Three types of drift

1. **Declared-to-applied drift:** Git changed, yet controller/rollout has not applied it.
2. **Applied-to-effective drift:** spec updated, yet runtime or layered overrides alter behavior.
3. **Policy-to-declared drift:** Git/IaC itself diverges from a new baseline or approved policy.

Identify the right drift type to pick the right action. GitOps reconciliation cannot fix a bad baseline; editing Git will not unstick a stalled rollout; reading a PodSpec will not resolve excess IAM permissions.

### 16.3. Emergency hotfix workflow

When a cloud bucket is accidentally public, on-call staff may need to block public access immediately via the control plane under emergency procedures before a PR completes. When doing so:

1. Record rationale, approver, resource ID, timestamp, and exact change.
2. Verify public access is genuinely blocked.
3. Update corresponding IaC/GitOps source so reconciliation does not restore the misconfiguration.
4. Reconcile actual state against templates after deployment.
5. Investigate root cause and add policy tests to prevent recurrence.
6. Assess whether unauthorized data access occurred under authorized procedures.

Never automatically "revert drift" when actual state is the **safer hotfix** and Git still holds the broken config. Determine which source of truth is right at incident time and update it before reconciling.

### 16.4. Immutable artifacts and runtime config

Immutable container images provide traceable builds, yet configs can still load from ConfigMaps, Secrets, env vars, service meshes, and cloud providers. An image digest proves only **part of runtime state**. Assurance records must tie artifacts to the config versions/effective policies active during testing.

## 17. Policy as code: detecting and blocking recurrence

Policy as code can check configurations pre-merge, at deployment, or post-deploy. Those three points carry distinct meanings.

| Stage | Check type | Key caveats |
|---|---|---|
| **Pre-commit/PR** | Validate templates, Terraform plans, Helm renders, static rules | Does not prove runtime applied it |
| **Admission/deploy** | Validate resources submitted to the API server | Scope and audit/enforce modes may vary |
| **Runtime/continuous** | Compare live resources against baseline, drift alerts | Requires freshness, scope, ownership, and exception handling |

Common tools depending on stack include OPA/Conftest, Kyverno, Gatekeeper, Terraform policy checks, cloud posture management, and custom validations. **Rule syntax, admission semantics, and scope vary by version**, so the example below shows logical structure rather than portable tool syntax.

### 17.1. Semantic policy check

```yaml
# Conceptual policy description, not a standard Kubernetes resource.
policy_id: "POL-CONTAINER-BASELINE-01"
target: "production application containers"
requirements:
  - "allowPrivilegeEscalation must be false"
  - "privileged must not be true"
  - "readOnlyRootFilesystem must be true, except authorized cases"
  - "unneeded Linux capabilities must be dropped"
  - "workloads must not use unapproved host mounts"
decision:
  on_violation: "deny or audit according to rollout plan"
  exception: "must have owner, scope, expiry, approval"
verification:
  - "policy unit tests"
  - "rendered manifest tests"
  - "admission outcomes"
  - "runtime inventory"
```

### 17.2. Testing the policies themselves

A policy blocking dangerous configurations should include:

- **Positive cases:** valid manifests are not wrongly rejected.
- **Negative cases:** manifests with prohibited settings are caught.
- **Missing-field cases:** omitted fields are handled per baseline.
- **Exception cases:** properly scoped/unexpired waivers apply; out-of-scope ones do not.
- **Mutation cases:** other controllers/webhooks do not produce non-compliant final state.
- **Runtime cases:** resources created before the policy went live are evaluated and remediated.

**Audit mode does not equal enforce mode.** A policy running in audit mode logs violations without blocking resource creation; state clearly whether claims cover *detection* or *prevention*.

### 17.3. Avoid breaking core operations with policies

Before enabling cluster-wide deny, evaluate inventory, false positives, special workloads, platform components, and exception workflows. A safe rollout path may proceed audit → review → canary enforce → broad rollout, depending on risk and deployment policy.

Never create permanent exceptions merely to silence alerts, nor block essential components just to achieve "zero violations."

## 18. Testing remediation: static, integration, and runtime

A configuration change requires multi-level verification because discrepancies can arise before, during, and after deployment.

### 18.1. Verification layers

| Layer | What is verified | Evidence |
|---|---|---|
| **Syntax/schema** | YAML/JSON/HCL/Helm templates structurally valid | Validator reports |
| **Policy/semantic** | Values match baseline and exceptions | Policy-as-code tests |
| **Render/plan** | Final rendered manifest/plan contains desired values | Rendered manifests, Terraform plan reviews |
| **Integration** | App, network, identity, storage still connect | Positive functional/security tests |
| **Negative security** | Unauthorized requests/identities/paths denied | HTTP/network/IAM/TLS tests |
| **Deployment verification** | In-scope targets received right configs | Rollout/resource revisions, actual state |
| **Runtime/effective** | Security properties hold for live processes/workloads | Authorized runtime inspection, behavior tests |
| **Resilience/rollback** | Changes do not cause outages or reintroduce defects | Controlled failure tests, rollback policies |
| **Continuous detection** | Drift or recurring misconfigurations trigger alerts | Alerts, reconciliation, audit records |

### 18.2. Both test types must go together

**Negative:** callers outside the admin network cannot reach management endpoints; workers cannot call forbidden destinations; service accounts cannot read another tenant's objects.

**Positive:** authorized health probes and monitoring keep working; workers reach DB/queues properly; valid roles download their own files.

With negative tests alone, a "block everything" config makes dashboards green while causing downtime. With positive tests alone, over-privileged paths can remain open.

### 18.3. Verifying runtime effectiveness

For Java/Spring, tests must traverse the real configured filter chain/routes; test helpers mocking principals may fail to test JWT signature/issuer/audience verification. For Kubernetes, inspect live workloads, init/sidecar containers, admission, and CNI. For IAM, verify the identity actually assumed by the workload—not an operator admin identity.

### 18.4. Reliability of test signals

A `403` test does not prove full risk mitigation if the API already enqueued a job before denying. A syntactically valid NetworkPolicy YAML does not prove CNI enforcement. Enabling a CloudTrail/audit toggle does not prove complete audit events arrive. Always link tests to the **security property to prove**, not just config values.

## 19. Rollout, rollback, and change governance

### 19.1. Rollout strategies

| Strategy | When appropriate | Key considerations |
|---|---|---|
| **Canary** | Security config changes risking connectivity/compatibility failures | Mixed-version duration, old-instance risk |
| **Rolling update** | Workloads with sufficient replicas/capacity | Readiness, version skew, policies for new pods |
| **Blue-green** | Clean cutover between two environments needed | Cross-environment drift, state and data |
| **Change window** | Infrastructure edits with expected downtime | Business impact, recovery, escalation |
| **Emergency hotfix** | Urgent active exposure requiring containment | Auditing, approvals, reconciliation to source |
| **Phased policy enforcement** | New policies risk blocking valid workloads | Audit, exceptions, canary, enforce |

### 19.2. Rollbacks can drop security controls

If a new configuration breaks partner TLS, rolling back to "trust all" restores connectivity yet reopens man-in-the-middle risk. Consider:

1. Can we roll forward with a policy-compliant CA/certificate fix?
2. If rolling back is unavoidable, can we narrow exposure or restrict networks/features?
3. Who approves residual risk, and for how long?
4. Do the source of truth, tickets, and monitoring reflect actual state?
5. When must the finding be reopened?

**Rollback is a risk decision, not merely a DevOps action.** The older configuration may already have been proven non-compliant with security requirements.

### 19.3. Risks in multi-replica rollouts

A completed Deployment does not prove every Job, CronJob, worker, or namespace shares the same baseline. When autoscaling or controllers spawn new pods, stale templates can reintroduce non-compliant configs. Inspect **resource-creation paths** and admission policies across the entire lifecycle.

## 20. End-to-end scenario: multi-tenant learning platform

### 20.1. Architecture

Suppose the platform comprises:

- **learning-api:** Spring Boot handling learner/teacher permissions.
- **result-service:** stores exam results in PostgreSQL per tenant.
- **report-service:** receives score-export requests.
- **report-worker:** consumes queues and writes PDFs to object storage.
- **gateway/ingress:** routes and partially authenticates requests.
- **Kubernetes/cloud platform:** manages workloads, identities, and networking.

```mermaid
flowchart LR
    L["Learner / Teacher"] --> GW["Gateway / Ingress"]
    GW --> API["Learning / Result API"]
    GW --> REP["Report Service"]
    API --> DB[("Tenant database")]
    REP --> Q["Export Queue"]
    Q --> W["Report Worker"]
    W --> OBJ[("Object Storage")]
    API --> OBS["Audit / Monitoring"]
    W --> OBS
    IAM["Workload IAM"] --> W
    NET["Network / CNI Policy"] --> W
```

### 20.2. Four configuration findings

| Finding | Hypothetical observed state | Security risk |
|---|---|---|
| **CFG-F01** | `report-service` management endpoints routed to Internet | Discloses internal info or sensitive actions depending on endpoint |
| **CFG-F02** | Worker container allows privilege escalation | Amplifies impact if process is compromised |
| **CFG-F03** | Worker has broad egress to unneeded networks | Increases SSRF/exfiltration exposure |
| **CFG-F04** | Workload IAM permits reading/deleting multi-tenant reports | Large blast radius if identity is abused |

### 20.3. Differentiated triage

CFG-F01 requires confirming which endpoints are actually exposed, auth/network boundaries, profile/env overrides, and public ingress. CFG-F02 requires checking runtime/admission enforcement and exceptions. CFG-F03 requires inspecting combined policies and CNI. CFG-F04 requires assessing effective IAM permissions alongside object storage access controls.

**Four findings may coexist, yet they do not share a single remediation.** Controls span different owners and require distinct verification methods.

### 20.4. Remediation plan matrix

| Finding | Target state | Owner | Post-fix evidence |
|---|---|---|---|
| F01 | Management access restricted to approved networks/identities | API + Platform | Git config, ingress, HTTP negative/positive tests |
| F02 | Pods run with least-privilege securityContext | Platform + Java team | Render, admission, observed specs, startup tests |
| F03 | Egress limited to allowed paths | Platform/SRE | NetworkPolicies, CNI checks, allowed/denied network tests |
| F04 | Role/bucket policies follow least privilege | Cloud IAM + Service owner | Effective IAM evaluation, cross-tenant denied tests |

### 20.5. Cases still failing despite green CI

- F01: `application-prod.yml` is clean, yet an environment variable still overrides it.
- F02: New pod template is clean, yet an older Job still spawns with the flawed securityContext.
- F03: Default-deny exists, yet another policy still allows all egress.
- F04: Role actions were narrowed, yet the bucket policy still permits public read.

These demonstrate why **desired state, applied state, and effective behavior** must be evaluated separately.

### 20.6. Accurate assurance conclusion

**Inappropriate:** "All misconfigurations are fixed because policy scans report zero findings."

**More accurate:** "In release R, cluster C, and cloud account A, findings F01–F04 were reconciled against baseline version B; in-scope resources passed config and negative/positive tests per the matrix. One CronJob in another environment remains unassessed with an assigned owner and deadline; closure applies strictly to the verified scope."

This conclusion is sound because it explicitly states **scope, timestamp, methodology, evidence, and limitations**.

## 21. Assurance claims and verification matrix

**Configuration assurance** does not merely prove a config file value is "right"—it proves security objectives are satisfied by effective controls.

### 21.1. Claims must be explicitly scoped

**Overly broad:** "The Kubernetes cluster is secure."

**Verifiable:** "For the two `report-worker` replicas in namespace `learning` on cluster `C` at release `R`, effective container security configuration satisfies baseline `CFG-CON-02`; legitimate import/export functions operate normally, and no out-of-policy privileges were found in the executed checks."

The second claim bounds **asset, environment, artifact, requirement, and test scope**, allowing evidence-based evaluation.

### 21.2. Tree-structured assurance case

```text
GOAL: Configuration remediation meets security objectives
      for report-service + report-worker within release R scope.
 |
 +-- CLAIM A: Baseline is sound and approved
 |     +-- Evidence: requirement IDs, policy version, approvals
 |
 +-- CLAIM B: Configuration sources were properly updated
 |     +-- Evidence: Git/IaC diffs, code reviews, rendered manifests
 |
 +-- CLAIM C: New configs were applied to all in-scope resources
 |     +-- Evidence: deployment revisions, resource inventory, image IDs
 |
 +-- CLAIM D: Controls are actually effective
 |     +-- Evidence: HTTP, network, IAM, runtime security tests
 |
 +-- CLAIM E: Legitimate business behaviors still operate
 |     +-- Evidence: startup/health, DB, queue, storage positive tests
 |
 +-- CLAIM F: Drift/exceptions are monitored
       +-- Evidence: policy gates, monitoring, approved exceptions
 |
 +-- ASSUMPTIONS: Test fixtures and identities represent real policies
 +-- LIMITATIONS: Provider-managed control plane is out of scope
```

### 21.3. Claim – acceptance criteria – evidence

| Claim | Acceptance criteria | Appropriate evidence |
|---|---|---|
| **CLM-CFG-01: Baseline aligned** | Sources and runtime state map to approved baseline | Baseline version, policy-as-code report |
| **CLM-CFG-02: No faulty overrides** | All effective in-scope sources reconciled | Runtime property provenance, deployment/env inventory |
| **CLM-CFG-03: No exposed management endpoints** | Out-of-policy callers cannot reach sensitive functions | Gateway/Actuator config, HTTP negative tests |
| **CLM-CFG-04: Workloads least-privileged** | Pods hold approved securityContext and supporting controls | Pod/admission inventory, runtime checks |
| **CLM-CFG-05: Network properly segmented** | Only valid destinations/protocols permitted by policy | Policies + CNI support + allowed/denied traffic tests |
| **CLM-CFG-06: Least-privilege IAM** | Workloads restricted to policy actions/resources | Role and resource policies, effective permission tests |
| **CLM-CFG-07: Data/secrets protected** | Logs, configs, and storage expose no credentials/PII against policy | Redaction tests, secret/ACL/retention verification |
| **CLM-CFG-08: No business regression** | APIs, queues, health, and valid flows operate | Functional/integration tests, SLO monitoring |
| **CLM-CFG-09: Full scope rollout** | All workloads/namespaces/regions in finding checked | Resource lists, revisions, deployment records |
| **CLM-CFG-10: Drift detected** | Unapproved configs blocked/alerted per policy | Policy checks, audit events, reconciliation alerts |
| **CLM-CFG-11: Residual risk governed** | Exceptions have owners, approvals, time limits, verified controls | Risk register, exception reviews, monitoring |

### 21.4. Bidirectional evidence traceability

**Forward traceability:** requirement → policy → artifact → deployment → test → evidence.

**Backward traceability:** runtime resource → config source/version → approval → requirement → risk.

Tracing only top-down from Git misses manually created resources outside Git. Inspecting only running resources loses why a setting exists or who owns maintaining it.

## 22. Auditable remediation and retest records

### 22.1. YAML template for a configuration finding

```yaml
finding_id: "CFG-F-DEMO-001"
category: "Security misconfiguration"
service: "report-service"
environment: "staging-isolated"
resource:
  cluster: "cluster-C"
  namespace: "learning"
  workload: "report-service"
  kind: "Deployment + Ingress"
control:
  baseline_id: "CFG-API-01"
  baseline_version: "2026-demo-v1"
  requirement: "Management endpoints permitted only across admin boundary"
observed:
  management_exposure: "Route exists outside permitted scope"
  discovery_method: "Approved configuration review and HTTP test"
  evidence: "restricted://<initial-finding-evidence>"
risk:
  scenario: "Out-of-scope callers can reach sensitive endpoints"
  impact: "Information disclosure or admin actions depending on endpoint"
  priority: "Per organizational risk assessment"
root_cause:
  configuration_source: "Ingress override unmanaged alongside app config"
  systemic_scope: "Check deployments sharing the same chart"
remediation:
  owner: "application-and-platform-team"
  change_id: "<approved-change-id>"
  source_commit: "<reviewed-commit>"
  approach: "Restrict endpoint exposure and ingress route"
  artifact_digest: "sha256:<approved-image-digest>"
  config_version: "<approved-config-revision>"
verification:
  methods:
    - "Rendered IaC/policy checks"
    - "Observed ingress and application config"
    - "Allowed/denied management access tests"
  result: "PENDING"
  retest_evidence: []
limitations:
  - "Other production regions excluded from this check"
decision:
  status: "RETEST_PENDING"
  risk_owner: "<authorized-risk-owner>"
  security_reviewer: "<authorized-reviewer>"
  reviewed_at: "<verification-timestamp>"
```

This is a **hypothetical template**; bracketed placeholders must be replaced with real values. Never mark `VERIFIED` before collecting evidence and checking the exact deployed version.

### 22.2. Configuration-specific retest plan

| Test ID | Target | Negative test | Positive test | Evidence |
|---|---|---|---|---|
| RC-01 | Actuator | Unauthorized callers cannot view sensitive endpoints | Approved health probes succeed | HTTP + ingress/runtime |
| RC-02 | Pod securityContext | Non-compliant manifests/Pods alerted/blocked per policy | Valid workloads start normally | Policy tests + observed resources |
| RC-03 | Egress | Worker cannot reach forbidden test addresses | Approved DB/queue/partner paths work | Network telemetry + integration |
| RC-04 | IAM | Workload cannot read/delete out-of-scope objects | In-scope file writes succeed | Identity-based access tests |
| RC-05 | TLS | Client rejects invalid hostnames/certs | Client connects to trusted servers | TLS integration tests |
| RC-06 | Logging | Synthetic secret does not appear in logs | Required audit events still emitted | Redacted logs + configs |
| RC-07 | Multi-instance | Zero replicas retain flawed config | All instances healthy | Inventory + revisions |
| RC-08 | Drift | Unapproved configs detected | Reconciles to baseline when appropriate | Alerts/policy reconciliation |

### 22.3. Evaluating retest outcomes

| Outcome | Meaning | Action |
|---|---|---|
| **PASS** | Tests executed and satisfy acceptance criteria in scope | Store evidence, evaluate closure |
| **FAIL** | Still violates requirements or causes regression | Rework, reassess risk |
| **PARTIAL** | Some resources/paths pass, others fail | Keep finding open or split scope explicitly |
| **INCONCLUSIVE** | Insufficient data or unreliable test environment/harness | Fix test, re-run |
| **SKIPPED / NOT_RUN** | Test not executed | Never count as pass |
| **NOT_APPLICABLE** | Does not apply per verified architecture/requirement | Record rationale, reviewer, and scope |

**A passing test on one Pod does not clear an entire Deployment** if other replicas, InitContainers, Jobs, or regions remain untested.

## 23. Cases of incomplete remediation

### 23.1. Source fixed, yet runtime holds flawed values

Causes may include config overrides, unfinished rollouts, or unreloaded processes. Actions:

- Reconcile Git commits against deployment revisions and config sources.
- Verify required restart/reload behavior for the specific setting.
- Assess every in-scope instance, not just one pod.
- Retest the control at runtime once rollout finishes.

### 23.2. Policy applied, yet unenforced

A policy engine in `audit` mode generates violations without denying creation. Separate **detection** from **prevention** claims, and verify effective admission modes and policy coverage.

### 23.3. Default deny enabled, yet another rule permits traffic

In Kubernetes, applicable NetworkPolicies combine as an allow union per direction. Inspect all policies selecting the pod and CNI enforcement. Never infer from the name `default-deny` that all egress is blocked.

### 23.4. Public route closed, yet direct access stays open

An ingress rule may block the Internet while another load balancer or service endpoint outside the gateway remains reachable. Boundary verification must cover all in-scope paths, including host/network identities.

### 23.5. Cloud role narrowed, yet resource policy stays open

Effective permissions combine identity policies, resource policies, trust relationships, and other mechanisms. Test against actual principals/resources rather than reading one policy document.

### 23.6. Old exception no longer appropriate

An exception opening a port strictly for infrastructure migration may expire or outlive its business context. Never continue treating a deviation as valid merely because it was once approved. Set reassessment triggers and notify owners.

### 23.7. Scanner reports "compliant" after losing inventory

If a workload vanishes from a scanner while still running, "0 violations" may reflect **coverage loss**. Monitor inventory completeness, freshness, and collection errors; never equate missing data with secure.

## 24. Exception and residual risk management

Some configurations legitimately diverge from baselines—e.g., a special workload needing host devices or a legacy service incompatible with newer mTLS. These require a **conditional exception** rather than disabling cluster-wide policies.

### 24.1. Minimal exception template

```yaml
exception_id: "CFG-EX-DEMO-01"
baseline_id: "CFG-CON-02"
asset: "legacy-conversion-worker"
scope:
  cluster: "cluster-C"
  namespace: "conversion-test"
  workload: "legacy-conversion-worker"
reason: "Native plugin not yet compatible with part of hardening baseline"
deviation:
  property: "readOnlyRootFilesystem"
  approved_value: false
residual_risk:
  scenario: "Process can write to the container root filesystem"
  impact: "Increased file tampering risk inside container if compromised"
compensating_controls:
  - "Least-privilege workload identity"
  - "Restricted ingress/egress and input sources"
  - "Runtime monitoring with alerting"
verification:
  - "Network negative tests"
  - "IAM permission checks"
  - "Observed pod securityContext and audit logs"
owner: "conversion-service-owner"
approved_by: "<authorized-risk-approver>"
expires_at: "<approved-expiry-date>"
remediation_plan: "Replace native plugin and switch to read-only root filesystem"
reassessment_triggers:
  - "Plugin or image changed"
  - "Network exposure changed"
  - "New vulnerability or exploitation signal"
status: "CONDITIONAL_ACCEPTANCE"
```

**Exceptions are valid only within approved scope/conditions.** Never cite "need the app to run" for indefinite exemptions. Policy engines must distinguish valid waivers from unexempted resources and flag expirations.

### 24.2. Mitigation does not replace root fixes

A WAF rule or network restriction can reduce exposure without eliminating an application root cause. If remediation requires fixing object authorization, blocking a URL pattern does not mean the control is properly implemented. Records should state **mitigated pending fix** alongside verified conditions.

### 24.3. When to escalate?

- Real finding carries high risk or active exploitation.
- Critical asset loses an essential security control.
- Cannot remediate within the approved SLA.
- Exception expires or compensating controls lose effectiveness.
- Configuration changes risk major outages or disrupting exams.
- Evidence indicates unauthorized access to personal data/exam scores.

Where indicators of compromise or real data leakage exist, coordinate with incident response and preserve evidence under dedicated procedures rather than treating it as a routine config ticket.

## 25. Ownership and operational accountability

| Role | Responsibility |
|---|---|
| **Service owner** | Define business criticality and own finding remediation |
| **Platform/SRE** | Control deployments, Kubernetes/networking, monitoring, recovery |
| **App/Java team** | Spring configurations, identity integration, logging, and test code |
| **Cloud/IAM team** | Roles, resource policies, cloud control plane, and least privilege |
| **Security architecture/AppSec** | Baselines, requirements, threat models, and security reviews |
| **Vulnerability/configuration management** | Inventory, drift, SLAs, findings, exception lifecycles |
| **Risk owner** | Accept residual risk within authority; not automatically the operator |
| **Release/change approver** | Approve changes and rollout/rollback conditions |
| **Audit/assurance reviewer** | Inspect scope, independence, provenance, and evidence quality |

### Accountability example

A finding exposing `/actuator/env` may require Java devs to fix properties, Platform to adjust ingress, SRE to deploy, AppSec to verify access policies, and the service owner to confirm business impact. Without a coordinator, each team may declare "my part is done" while the public path stays open.

**A finding should carry one clear end-to-end status**, even when remediation spans subtasks across teams. Split subtasks if helpful, reconciled against shared acceptance criteria.

## 26. Metrics for a configuration remediation program

| Metric | Value | Interpretation caveats |
|---|---|---|
| **Configuration inventory coverage** | Share of resources with owners, config sources, and baselines | Uninventoried assets do not equal compliant |
| **Effective compliance coverage** | Percentage of resources meeting controls post-runtime verification | Static scans alone distort assessments |
| **Time to triage** | Detection to owner, scope, and priority | Fast does not mean accurate |
| **Time to contain** | Urgent risk detection to active interim control | Contained does not mean fixed |
| **Time to verified remediation** | Finding to runtime retest/closure | Measure separately from merge/apply time |
| **Drift detection latency** | Time to catch out-of-source/policy changes | Requires measuring freshness and collector health |
| **Drift recurrence** | Defective configs reappearing after fixes/rollbacks | Needs resource mapping and root cause |
| **Policy gate effectiveness** | Rules blocking errors pre-deploy or alerting accurately | Watch false positives, false negatives, and audit/enforce |
| **Exception age/expiry** | Overdue exceptions or those missing controls | Never optimize by deleting records |
| **Failed retest / reopen rate** | Partial fixes or reintroduced defects | Encourages learning from root causes |
| **Change-caused security regressions** | Security fixes breaking/drifting other controls | Reflects test plan quality |
| **Business availability after hardening** | SLOs, health, latency post-change | Never trade security for uncontrolled outages |
| **Evidence completeness** | Closures holding policy, artifact, runtime, and test evidence | Complete fields do not prove accurate evidence |

### Do not optimize metrics by reducing checks

If measured solely by "noncompliant findings," teams might disable rules, bulk-suppress alerts, or stop collecting data. A mature assurance program measures **inventory completeness, ability to prove control effectiveness, high-risk remediation time, and recurrence rates**—not just one dashboard number.

## 27. Common pitfalls

| Mistake | Why dangerous? | Fix |
|---|---|---|
| Editing YAML and immediately closing finding | Does not prove runtime picked up the change | Source → deploy → effective validation |
| Looking only at scanner compliant status | May lack inventory or policy coverage | Coverage/freshness/runtime evidence |
| Assuming "default deny" blocks everything | Other policies may allow; CNI might not enforce | Evaluate all policies and behavior tests |
| Testing only one replica/region | Other instances retain old configs | Scope inventory and every workload |
| Applying strict configs without integration tests | Triggers outages and insecure rollbacks | Positive + negative tests, canaries |
| Putting all secrets in env vars as "good enough" | Process/log/debug rights can still leak | Secret lifecycle, least privilege, redaction |
| Narrowing IAM only on identity policies | Resource-based policies may still permit access | Effective permissions and resource policy review |
| Closing ingress while keeping direct routes | Boundaries can be bypassed | End-to-end reachability inventory |
| Blocking CORS and assuming BOLA is fixed | CORS does not replace server authorization | Test object/function/property permissions |
| Disabling CSRF for "stateless REST" | Cookie/Basic credentials may remain ambient | Threat-model actual authentication flows |
| Enabling policy in audit mode and claiming blocked | Audit is not enforce | Clearly separate prevention/detection claims |
| Runtime hotfixes without updating IaC | Reconciliation restores defective config | Reconcile source of truth right after hotfix |
| Rollbacks failing to reopen findings | Security risks reappear | Versioned findings + drift alerts |
| Accepting unowned or expired exceptions | Risks persist unmanaged | Scoped waivers, expiry, reassessment |
| Logging less and losing audit visibility | Hampers violation detection/investigation | Data minimization and event quality |
| Ignoring init containers/sidecars | Parts of workloads escape baselines | Inventory every container/entry point |
| Treating "not reproducible" as fixed | Tests may be wrong or environments differ | Inconclusive + investigate and retest |

## 28. Configuration remediation checklist

### A. Intake and risk assessment

- [ ] Finding includes asset/resource ID, environment, owner, version, and evidence?
- [ ] Violated baseline/security requirement confirmed?
- [ ] Desired/applied/effective configurations reconciled?
- [ ] Exposure, exploitability, business impact, and affected scope assessed?
- [ ] Duplicates, false positives, or active exceptions checked?
- [ ] Escalation/containment triggered for severe risk or incidents?

### B. Root cause and fix design

- [ ] Config source, precedence, overrides, and managing controllers identified?
- [ ] Blast radius assessed across environments, clusters, namespaces, and tenants?
- [ ] Target config and measurable acceptance criteria defined?
- [ ] Positive tests for valid flows and negative security tests prepared?
- [ ] Impact on networking, IAM, TLS, health, logging, and availability checked?
- [ ] Rollback/roll-forward and authorized exceptions/mitigations ready if needed?

### C. Build, policy, and deployment

- [ ] Change resides in source of truth or emergency hotfix reconciled?
- [ ] Git/IaC/Helm reviews and policy-as-code tests passed?
- [ ] Rendered/deployment plans reflect accurate values?
- [ ] Build, config revision, resource IDs, and approvals linked for traceability?
- [ ] Canary/rolling/change window and stop conditions defined?
- [ ] Admission, sidecars, Jobs, autoscaling, and policy modes checked?

### D. Effective verification

- [ ] Every resource in finding scope holds the new configuration?
- [ ] Runtime behavior verified, not just source/pod specs?
- [ ] Unauthorized paths blocked per requirement?
- [ ] Valid functions, health/monitoring, and dependencies remain operational?
- [ ] Alternate ingress, direct service access, and inherited IAM/policies reviewed?
- [ ] No secret/PII exposure or logging regressions?
- [ ] Retest results distinguish PASS/FAIL/PARTIAL/INCONCLUSIVE/SKIPPED?

### E. Closure and continuous operations

- [ ] Evidence complete: baseline, finding, PR, config version, rollout, tests, runtime?
- [ ] Reviewer/sign-off and properly scoped closure recorded?
- [ ] Residual risks/exceptions carry owners, scope, expiry, and verified controls?
- [ ] Drift monitoring/admission/policy gates prevent recurrence?
- [ ] Re-review triggers set for config, threat, runtime, or exposure changes?
- [ ] Findings and statuses consistent across security trackers, risk registers, and deployment records?

Checklists bring structure. **A "baseline compliant" result holds assurance value only when the inspected configurations truly govern the security behavior of in-scope assets.**

## 29. Scenario exercise

A Java/Spring Boot system handling records and exam results runs three production environments across two regions. Following a configuration review, the report lists:

1. **CFG-A:** `report-service` uses `management.endpoints.web.exposure.include: "*"` in an environment variable even though Git restricted the list; a secondary ingress routes to the management port.
2. **CFG-B:** `report-worker` has NetworkPolicy `default-deny-egress`, yet another policy in the namespace allows `0.0.0.0/0`; the worker must reach approved DB/queue/partner endpoints.
3. **CFG-C:** Worker IAM role permits reading/deleting all report files; the bucket policy contains an old public-read rule.
4. **CFG-D:** A new Helm chart added `allowPrivilegeEscalation: false`, yet an older CronJob spawns pods from the prior chart version; production still runs weekend batch jobs.

Developers merge PRs fixing application YAML and NetworkPolicies. Terraform plans are also approved. CI reports policy checks passing, yet rollouts remain incomplete.

### Tasks

1. For each finding, specify **desired**, **applied**, and **effective** states requiring verification.
2. Identify which configuration sources can override or introduce drift.
3. Analyze risk, exposure, and blast radius across the four findings beyond mere severity labels.
4. Propose a remediation sequence while the platform serves live exams, including containment steps.
5. Design target configs for management endpoints and acceptance criteria across both app and ingress.
6. Explain why a `default-deny` NetworkPolicy does not prove F-B is resolved.
7. Write a positive/negative egress test matrix that avoids impacting out-of-scope infrastructure.
8. Propose how to verify effective IAM permissions and bucket policies using synthetic data.
9. Outline how to update the CronJob/source chart and check newly spawned pods.
10. Design rollout and rollback plans that avoid reintroducing flawed configurations.
11. Build a table `finding → baseline → root cause → owner → remediation → evidence → retest status`.
12. Write two scoped assurance claims with limitations, stating conditions blocking finding closure.
13. Design one policy-as-code gate and one continuous drift alert for recurring defects.
14. If the team must temporarily open an egress rule during an incident, propose an exception with owner, expiry, and controls.

### Self-assessment guidance

A strong response refuses to accept "PR merged," "Terraform plan approved," or "default-deny exists" as final proof. Answers must inspect **environment overrides, ingress bypasses, NetworkPolicy unions, effective IAM/resource permissions, legacy CronJobs, and actual behavior**. Conclusions lacking evidence must stay under investigation rather than auto-closing.

## 30. Self-review questions and summary

### 30.1. Self-review questions

1. What is configuration remediation, and how does it differ from editing a configuration file?
2. Why distinguish desired, applied, and effective states?
3. Is drift automatically a vulnerability? When is it a valid exception?
4. Why do security baselines require asset scope, versions, owners, and verification methods?
5. Which sources can override a property in a Spring Boot application?
6. Why does an accurate `application-prod.yml` not prove production management endpoints are secure?
7. Why does a successful `helm upgrade` not prove all in-scope pods are fixed?
8. Why is a `default-deny-egress` policy insufficient to conclude Kubernetes blocks egress?
9. How does policy as code in audit mode differ from enforce mode?
10. What conditions must be checked before switching from audit to enforce on a cluster?
11. Why can a non-root container still hold overly broad IAM permissions?
12. What makes effective cloud IAM policies hard to deduce from a single allow statement?
13. After fixing a public bucket, what evidence confirms anonymous access is truly blocked?
14. Why can disabling TLS certificate validation to restore connectivity be a security regression?
15. Can a CORS rule replace object-level authorization?
16. Why is disabling logging insufficient remediation for sensitive data leakage in logs?
17. If a secret leaked into Git history, is moving it to a secret manager enough?
18. When must an emergency hotfix be reconciled into IaC/GitOps, and why?
19. How do negative and positive tests complement each other during network hardening?
20. When must queues, CronJobs, sidecars, or regions beyond the main deployment be inspected?
21. Why can an `INCONCLUSIVE` retest never be marked `PASS`?
22. How must a strong assurance claim state scope, versions, methods, and limitations?
23. Which fields must risk acceptance include so it does not become an indefinite exception?
24. When a rollback redeploys an older chart, how should findings and drift alerts be handled?
25. Which metrics reflect remediation effectiveness rather than closed ticket counts?

### 30.2. Core takeaways

- **Configuration remediation means fixing and proving security controls are effective**, not merely editing Git/YAML values or tool statuses.
- Always distinguish **desired → applied → effective states**. Discrepancies arise in config precedence, overrides, admission, cloud resource policies, rollouts, or runtime.
- Baselines must be defined **by asset, environment, threat scenario, requirement, and verification criteria**—never applied mechanically to every workload.
- **Risk-based triage** weighs exploitability, exposure, business impact, effective controls, and uncertainty.
- **Root cause and blast radius** dictate remediation scope; one template can span clusters/regions, and one policy can be overridden by another.
- **IaC/GitOps and policy-as-code** govern sources and prevent drift, yet do not replace runtime/behavioral verification.
- Remediation needs both **negative security tests** and **positive functional tests**; a "block everything" setting is no success if it halts business operations.
- Exceptions require **owners, authority, conditions, expirations, compensating controls, and evidence**, never using suppressions to mask risk.
- Assurance chains trace **risk → baseline/control → finding → fix → review → artifact/config → rollout → runtime verification → retest → closure**.
- **Continuous security assurance** catches drift, rollbacks, and changes that invalidate prior conclusions.

### Guiding references

- **NIST SP 800-53 — Security and Privacy Controls for Information Systems and Organizations:** controls for configuration management, least privilege, auditing, and access control.
- **NIST SP 800-128 — Guide for Security-Focused Configuration Management of Information Systems:** security-focused configuration management programs.
- **NIST SP 800-218 — Secure Software Development Framework (SSDF):** verification, change, and remediation practices in the SDLC.
- **CIS Benchmarks and CIS Controls:** hardening/baseline references; reconcile against product/version and apply by risk.
- **Kubernetes Documentation — Security Context, Pod Security Standards, Network Policies, Admission Controllers:** configuration mechanics and enforcement limits.
- **Spring Boot Reference Documentation — Externalized Configuration and Actuator Endpoints:** configuration precedence, properties, and securing management endpoints per app version.
- **OWASP Application Security Verification Standard (ASVS) and Cheat Sheet Series:** verification requirements for TLS, authentication, CORS, CSRF, logging, secrets, and APIs.
- **Open Policy Agent / Gatekeeper / Kyverno documentation:** policy-as-code/admission checks per running version.
- **Cloud provider IAM/Storage/Logging security documentation:** effective permissions, resource policies, least privilege, and auditing per real service.
- **NIST SP 800-40 Rev. 4 — Guide to Enterprise Patch Management Planning:** organizing risk-based vulnerability/configuration remediation and evidence.

In real deployments, verify documentation versions, platform configurations, and authorized access scope. **A configuration finding should be considered resolved within a defined scope only when evidence shows the right control is applied, genuinely protects required behavior, and leaves no risk outside approved decisions.**
