# Secure configuration: Establishing secure configurations and proving system compliance

## 1. Learning objectives

After this lesson, learners can:

- Explain what **secure configuration** is and why secure configuration must be continuously verified within a **security assurance** program.
- Build a **security configuration baseline** based on risk, system type, and environment; distinguish desired state from running state.
- Apply hardening principles such as *least privilege*, *least functionality*, *deny by default*, data protection configuration, secrets management, and logging.
- Design processes for change control, configuration testing, detecting **configuration drift**, and managing time-bound exceptions.
- Build an evidence chain from security requirements to configuration policies, check results, and remediation actions.

## 2. What is secure configuration?

**Secure configuration** is the selection, establishment, maintenance, and verification of configuration values so that a component provides only the required functionality, enforces appropriate privileges, and meets defined security requirements. Targets may include operating systems, databases, API gateways, web servers, service identities, cloud infrastructure, containers, Kubernetes, or applications.

For example, an API service needs database access to read order information. Secure configuration may require:

- The database account only has permissions on the required tables and operations.
- Connections to the database are encrypted and verify the server identity.
- Administrative and database ports are not exposed directly to the Internet.
- Secrets are provisioned via a secrets management mechanism; they are not written into images, configuration files in Git, or logs.
- Audit logs record configuration changes that have a security impact.

The distinguishing feature of **configuration assurance** is the follow-up question: **What reliable evidence shows that those configurations have been deployed, remain effective, and continue to match the current risk?**

A configuration standard document only describes *intent*. Manifests in Git or IaC templates express *desired configuration*. Only check results on actual resources help confirm the *effective configuration at the time of measurement*. These three layers can diverge due to manual changes, deployment errors, provider updates, or a component modifying its own configuration.

### Distinguishing key concepts

| Concept | Meaning | Common output |
|---|---|---|
| **Secure defaults** | Default values that restrict privileges and attack surface | Management ports closed; debug features disabled |
| **Hardening** | Removing unnecessary features, permissions, and settings | Unneeded services disabled; Linux capabilities dropped |
| **Configuration baseline** | Minimum approved configuration set for a specific asset class and environment | Baseline version, rule ID, required values |
| **Configuration compliance** | Degree to which actual configuration satisfies applicable rules | PASS/FAIL results, scope, and exceptions |
| **Configuration drift** | Discrepancy between running state and approved state | Discrepancy record, root cause, remediation history |
| **Configuration assurance** | Collecting and evaluating evidence to establish confidence in configuration state | Qualified conclusion, evidence, open gaps |

**Note:** A system that "passes 100% of rules" can still be insecure if the baseline misses requirements, checks do not cover runtime, or evaluators do not understand the threat model.

## 3. From risk to configuration baseline

A baseline should not be a verbatim copy of a generic checklist. Targets, risks, and operational constraints must be identified before setting specific values.

### 3.1. Defining scope and reference sources

1. **Asset inventory:** components, owners, versions, environments, deployment locations, processed data, and dependent connections.
2. **Risk classification:** data sensitivity, Internet exposure potential, component privileges, and impact if compromised.
3. **Requirement identification:** requirements from threat models, internal policies, contracts, applicable regulations, and risk acceptance decisions.
4. **Reference source selection:** vendor hardening guides, **CIS Benchmarks** matching the product/version, and **NIST SP 800-53** control families such as CM-2 (baseline configuration), CM-3 (configuration change control), CM-6 (configuration settings), and CM-7 (least functionality). Apply only items appropriate to the system.
5. **Verification rule definition:** for each requirement, define expected value, actual measurement method, pass threshold, priority, owner, version, and exception rationale (if any).

A useful baseline must answer: *which assets it applies to, at which version, by which criteria, who approved it, who owns it, and when it is verified?*

### 3.2. Common control domains

| Configuration surface | Settings to review | Risk of misconfiguration | How to collect evidence |
|---|---|---|---|
| OS / host | Startup services, privileged accounts, SSH/RDP, firewall, updates | Compromise via unnecessary services, privilege escalation | Configuration snapshots, inspection agents, version inventory |
| Network / cloud | Inbound/outbound rules, public endpoints, network segmentation, remote management | Resource exposure, lateral movement | Cloud API config queries, effective rulesets, controlled connectivity tests |
| Identity / IAM | Roles, API permissions, service accounts, strong authentication, token lifetime | Privilege abuse, administrative takeover | Effective permissions analysis, IAM audit |
| Web / API | TLS, CORS, security headers, debug mode, request limits | Data leakage, browser-based attacks, or API abuse | Response checks, TLS handshake, runtime config |
| Database / storage | Network exposure, encryption, audit, technical accounts, backups | Data leakage or tampering, loss of recoverability | Resource metadata, effective privileges, restore tests |
| Container / Kubernetes | Images, container privileges, seccomp, service accounts, admission policy | Container escape, unnecessary API access | Manifest inspection, admission policies, running pod queries |
| Secrets and logging | Secret sources, rotation, log read permissions, retention | Credential exposure, inability to investigate incidents | Secret metadata, access policies, change logs, and test evidence |

Not every rule applies identically: for example, a batch job does not need inbound traffic, whereas a public API needs a controlled endpoint. Blocking all traffic can cause outages if legitimate dependency flows are overlooked.

### 3.3. Example: translating risk into acceptance criteria

Suppose the `payments-api` service runs on Kubernetes and processes payment data through an API:

| Risk / requirement | Baseline rule | Verification method | Enforcement level |
|---|---|---|---|
| Application is exploited and escalates privileges | Container must not escalate privileges or run as root without an approved justification | Manifest policy scan **and** running pod inspection | Block release on violation |
| Credential exposure | Do not store secrets in images/Git/logs; secret access follows need-to-know | Secret scanning, permission checks, rotation procedure tests | Block release if secret exposed |
| Attacker lateral movement | Allow only required flows via NetworkPolicy/firewall | Review effective configuration and test allowed/blocked flows | Block release for critical paths |
| Out-of-process configuration changes | Every production change has an owner and approval trail | Compare actual state against Git/IaC, audit logs | Alert and remediate within SLA |

Enforcement levels must be based on impact, exploitability, and compensating controls, not merely the count of failed rules.

## 4. Design principles for secure configuration

### 4.1. Attack surface reduction

- **Deny by default:** deny connections, actions, or identities that are not explicitly permitted. Open exceptions for specific business flows.
- **Least privilege:** user accounts, workloads, and automation have only the permissions needed for the time needed.
- **Least functionality:** disable legacy protocols, debug endpoints, sample accounts, and unused services.
- **Separation of duties:** those who modify sensitive configurations and those who approve/review them have distinct roles.
- **Secure by default:** provision new environments from hardened templates; avoid relying on manual steps remembered post-deployment.

### 4.2. Information protection and observability

- Require appropriate TLS for sensitive transport paths and verify peer identity; simply marking "TLS enabled" is insufficient if invalid certificates are accepted.
- Encrypt data at rest and control key access; protect backups commensurately with the sensitivity of the original data.
- Manage secrets using a dedicated system where appropriate, avoiding hardcoding; maintain revocation and rotation procedures for leaks.
- Configure logs to capture access events, permission changes, configuration changes, and security errors needing investigation, while **not logging tokens, passwords, or sensitive data** unnecessarily.
- Distinguish `development`, `staging`, and `production` modes. Production typically requires stricter settings such as disabling debug, protecting real data, controlled logging, and change approvals.

### 4.3. Reproducibility and verifiability

Place configurations under version control (Configuration as Code / Infrastructure as Code), apply peer review, policy-as-code, and repeatable deployment mechanisms. For values that cannot be stored in Git, manage secret **references** or **metadata**, never commit raw secrets.

Each rule should have a stable ID, description, source rationale, applicability conditions, and check method. Approved configurations must be tied to commit IDs, artifact versions, environments, and deployment timestamps for traceability.

## 5. Practical example: Hardening a Kubernetes Deployment

Consider a simple Deployment of `payments-api`. The following example focuses on several workload-level controls; **the image digest is an illustrative value** and must be replaced with the real image digest before running:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: payments-api
  template:
    metadata:
      labels:
        app: payments-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.com/payments-api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
          ports:
            - containerPort: 8080
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "500m"
              memory: "512Mi"
          volumeMounts:
            - name: tmp
              mountPath: /tmp
      volumes:
        - name: tmp
          emptyDir:
            sizeLimit: 64Mi
```

**Explanation of choices:**

- `runAsNonRoot` and `runAsUser` prevent running as root; the image and internal file permissions must be compatible with this UID.
- `allowPrivilegeEscalation: false`, dropping Linux capabilities, and `seccompProfile: RuntimeDefault` narrow process privileges. No single measure guarantees complete isolation.
- `readOnlyRootFilesystem: true` restricts writes to the image filesystem; the application needs explicitly provided temporary write areas, such as a volume mounted at `/tmp`. Size limits and cleanup must fit actual needs.
- `automountServiceAccountToken: false` avoids automatically mounting a Kubernetes API token when the application does not need to call that API.
- Pinning the image by digest reduces the risk of silent tag mutation; it must be combined with image provenance verification and vulnerability scanning.
- `resources` sets expected resource usage to mitigate local exhaustion impacts; this does not replace rate limiting, namespace quotas, or DoS protections.

This example does **not** represent the entire production baseline: it still requires NetworkPolicies for traffic, appropriate RBAC/service account rules, TLS policies at ingress/mesh, secret management, logging, and image verification. If a workload genuinely needs to use a Kubernetes API token, the token should not be disabled mechanically; instead, use a least-privilege service account and an appropriate token issuance mechanism.

### 5.1. Pre-deployment checks

In a CI pipeline, independent check steps can be executed:

```text
1. Lint/validate YAML schema and Kubernetes API version matching the cluster.
2. Policy checks: forbid privilege escalation, unapproved root,
   unpinned image tags, hardcoded secrets, overly broad permissions...
3. Scan images and dependencies; verify provenance/signatures if required.
4. Test deployment in a staging/test environment and verify behavior.
5. Record results, commit SHA, image digest, policy version, and approver.
```

Example of a small policy using **Conftest / Rego v1** that rejects containers that do not explicitly set `allowPrivilegeEscalation: false`:

```rego
package main

import rego.v1

deny contains msg if {
    some container in input.spec.template.spec.containers
    settings := object.get(container, "securityContext", {})
    object.get(settings, "allowPrivilegeEscalation", null) != false
    msg := sprintf("Container %q must disable privilege escalation", [container.name])
}
```

Save the policy as `policy/deployment.rego` and the manifest as `deployment.yaml` in a practice project, then run:

```bash
conftest test deployment.yaml --policy policy/
```

This rule intentionally demonstrates **one condition**. A complete baseline must include other rules, test policies with both passing and failing cases, and control approved exceptions. A Conftest pass on a YAML file does not yet prove that the cluster is running those exact values.

### 5.2. Verifying actual configuration

After a controlled deployment, collect effective configuration and check results on the actual workload:

```bash
kubectl -n production get deployment payments-api -o yaml
kubectl -n production get pods -l app=payments-api -o yaml
```

Compare relevant configuration fields from the Deployment and Pods against the approved baseline; also check admission policies, network connectivity, and effective permissions. Avoid storing raw objects containing sensitive information in the evidence repository. Verification may need to run under a suitably scoped read-only account.

To conclude that a workload is compliant, you must inspect **existing pods and actual runtime state**; looking only at declarative files or the Deployment can miss older pods still running during a rolling update.

## 6. Configuration control lifecycle

```text
Requirements & threat model
          ↓
Approved, versioned baseline
          ↓
Config templates / IaC / Policy-as-code
          ↓
Code review → Static checks → Testing
          ↓
Tracked deployment with change record
          ↓
Actual state inspection + drift detection
          ↓
Remediate drift / handle exceptions / update baseline
          ↺
```

### Design phase

Platform and security engineers define baselines for asset classes. Rules must have clear applicability conditions, such as "every production database containing sensitive data must have no public access" rather than "every database must reside in the same subnet."

### Change and deployment phase

Every security-relevant change must have a requester, impact assessment record, appropriate approval mechanism, link to a commit, and rollback plan. Pipelines enforce automated checks before allowing release. Emergency changes may follow a predefined expedited process but still require traceability and post-implementation review.

### Operations phase

Periodically collect actual state via APIs, agents, system queries, and controlled tests; compare against the baseline *applicable to that specific asset version*. Drift detection must distinguish:

- **Unauthorized drift:** an operator opens a port on production outside IaC, escalates IAM permissions, or disables logging.
- **Intentional drift:** an approved emergency change, which must update the configuration source, evidence, and expiration deadline.
- **Legitimate variance:** runtime values generated by the orchestrator such as pod IPs or auto-adjusted replica counts within limits. Not every textual difference should be treated as a security violation.

When impactful drift is detected, verify, prioritize, restore the secure configuration or apply compensating controls, and then re-verify actual state. Automated remediation is only appropriate for cases whose impact has been assessed and that include safeguards against service disruption.

## 7. Configuration assurance: Organizing evidence

Assurance activities should be structured along the chain:

**Security requirement → Risk → Control → Configuration value → Check → Evidence → Conclusion → Action.**

Example structure of a check record:

```yaml
asset: payments-api
environment: production
baseline_id: K8S-WORKLOAD-2026-01
control_id: CFG-K8S-003
requirement: "Container must not escalate privileges"
expected: "allowPrivilegeEscalation = false"
observed: false
result: PASS
checked_at: "2026-11-28T03:00:00Z"
source: "Kubernetes API - Pod runtime configuration"
artifact_digest: "sha256:<evidence-hash>"
owner: platform-security
```

This is an **illustrative record format**, not an actual check result. In a real system, also store a unique object identifier, rule set/tool version, and access-controlled path to the evidence. Timestamps must accurately reflect the observation time; a `PASS` result applies only to the measured target and timestamp.

### Assessing evidence reliability

| Question | Criteria to meet |
|---|---|
| **Right target?** | Includes asset ID, namespace/account, environment, version/instance |
| **Right criteria?** | Approved rule ID and baseline version, clear applicability conditions |
| **Right time?** | Timestamp and check frequency commensurate with rate of change |
| **Right source?** | Data source reflects actual configuration or effective state, not just design docs |
| **Repeatable?** | Stores tool version, scan parameters/scope, and check methodology |
| **Trustworthy?** | Write/modify permissions on evidence are restricted, with logs and checksums/signatures as needed |
| **Actioned?** | FAIL has an assignee, deadline, remediation evidence, and re-verification |

When a check fails to run, loses access permissions, encounters a tool error, or an asset has not been scanned, it must be recorded as **UNKNOWN / NOT ASSESSED**. Never collapse these cases into PASS.

### Three distinct compliance perspectives

1. **Design compliance:** templates, IaC, and policies describe the right configuration.
2. **Deployment compliance:** the deployed artifact corresponds to the approved version.
3. **Runtime compliance:** running components and effective policies satisfy the baseline when inspected.

Assurance is stronger when all three are linked by change ID, artifact, deployment target, and runtime evidence.

## 8. Exceptions, deviations, and residual risk

A baseline rule may conflict with a legitimate operational requirement. For example, legacy software may need to write to a default directory inside the image, preventing `readOnlyRootFilesystem` from being applied immediately. Do not silently drop the rule or mark it "passing" in this case.

A **governed exception** typically requires: affected asset and rule, technical justification, risk assessment, compensating controls, accountable owner, authorized risk acceptor, expiration date, and remediation plan. Upon expiration, it must be re-evaluated or closed.

Example:

| Field | Illustrative value |
|---|---|
| Asset / rule | `legacy-batch` / `CFG-K8S-004` |
| Reason | Application must write to the filesystem |
| Risk | Increased ability to modify files if the process is compromised |
| Compensating controls | Network restrictions, dropped capabilities, write permission granted only to the required directory |
| Remediation path | Move writes to a dedicated volume, test updated image |
| Decision | Temporary approval with owner and expiration date |

Expired exceptions, those lacking an approver, or those whose compensating controls are no longer adequate must return to the risk remediation queue. Distinguish **risk acceptance** from **confirming the configuration is secure**: these two conclusions are not synonymous.

## 9. Measuring effectiveness and common pitfalls

Metrics must reflect both **coverage** and **outcomes**. Candidate metrics include:

| Metric | Correct interpretation |
|---|---|
| Baseline coverage | Share of in-scope assets that have an appropriate, versioned baseline |
| Assessment coverage | Share of assets requiring checks that were successfully checked within the cycle |
| Compliance rate | Share of **applicable and checked** rules that pass; report unassessed rules and exceptions alongside |
| Drift detection latency | Time elapsed from when drift occurs to when it is detected |
| Remediation time | Time from detection to verified fix, segmented by risk severity |
| Exception aging | Count of open and overdue exceptions and their impact level |

Example: 90/100 checked rules pass, 10 rules were not evaluated; you cannot conclude 90% system-wide compliance if many assets remain unscanned. Denominators, scope, and timestamps must be disclosed in reports.

Common mistakes that distort evaluations:

- **Scanning configuration only at build time:** drift introduced post-deployment goes undetected.
- **Applying benchmarks mechanically:** misapplying exclusions or hardening that breaks business flows; evaluate applicability and run regression tests.
- **Relying solely on dashboard screens:** failing to retain rule versions, source data, or sufficient evidence to reproduce conclusions.
- **Ignoring effective permissions:** an IAM role appears minimal, yet inherited permissions, resource policies, or group memberships make effective access broader.
- **Overly verbose logging configurations:** inadvertently capturing tokens and sensitive data or increasing unauthorized access exposure.
- **Omitting new and decommissioned assets:** compliance metrics appear artificially inflated due to an inaccurate inventory scope.
- **Auto-remediating every deviation:** automation restoring state accidentally breaks a valid emergency change or causes an outage.

## 10. Practice exercise

**Scenario:** A cloud API operations team discovers three issues: an administrative port was temporarily opened to all IPs, a production Deployment is using the `latest` image tag, and the service is writing tokens into debug logs.

Create a table listing **risk, baseline rule, pre-deployment check method, runtime evidence, priority, remediation plan, and owner** for each issue.

**Self-assessment guidance:**

1. The admin port requires a rule blocking improper access and verification of effective firewall/security group rules; prioritize narrowing access scope immediately and investigating how long it was open.
2. The `latest` tag must be replaced with a verified digest; inspect the actual running image and protect the pipeline against unapproved artifacts.
3. Tokens in logs must be treated as potential credential exposure: stop logging them, restrict log read access, revoke/rotate potentially exposed tokens, assess blast radius, and add regression tests.

A complete solution must include both **preventive controls** and **post-deployment evidence**, an assigned owner, and finding closure criteria. Editing a manifest alone must never be treated as sole proof that a production issue has been resolved.

## 11. Core takeaways

Secure configuration is the combination of a **risk-aligned baseline**, **configuration managed as code**, **multi-stage checks**, and **valid runtime evidence**. Within the `SECURITY_SECURITY_ASSURANCE` service, this topic directly supports building evidence-based assessments proving that systems meet security objectives—from risk analysis and security controls to testing, auditing, and finding remediation.

A useful assurance conclusion must clearly state **which assets were evaluated, against which baseline, at what time, with what results, and what residual risk remains**. In doing so, secure configuration becomes an ongoing practice across both development and operations rather than a one-time hardening effort at installation.
