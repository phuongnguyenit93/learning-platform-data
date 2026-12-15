# Assume Breach

In an enterprise system, an attacker can obtain an employee's password, steal a login session, compromise an application server, or exploit a vulnerable library. If security design assumes solely that the internal network is always trustworthy and every component inside is safe, one initial foothold can become a launchpad to access many other systems.

**Assume breach** is a design and operational principle requiring an organization to consistently account for the possibility that an account, device, application, or workload has already been compromised. Under that assumption, the system must restrict permissions and access scope, observe activity, detect anomalous behavior, isolate affected components, and recover under control. This principle is a core pillar of **Zero Trust** thinking.

In a **security assurance** program, Assume breach poses a practical question: *If one layer of defense has failed and an attacker holds an initial foothold, can the remaining control layers prevent lateral spread to other assets, detect dangerous behavior, limit damage, and support recovery?* Answers must rest on testing, configuration, operational data, and traceable evidence.

## 1. Understanding the Assume breach principle properly

Assume breach is not a declaration that the system has definitely been compromised. It is a conservative design and testing assumption: **never rely on the belief that a single defensive layer will always stop every attack**. The organization still prevents intrusions, while simultaneously preparing for when prevention fails.

Questions reflecting this mindset:

- If an employee's password or token is stolen, which applications and data can an attacker reach?
- If a workload is hijacked, which internal services can it call, which secrets can it read, and where can it exfiltrate data?
- If a server in an application subnet is controlled, do network segmentation and access policies block lateral movement?
- If an administrative account is compromised, are there privilege limits, strengthened authentication, approvals, and activity logging?
- If data is altered or encrypted without authorization, can the organization detect it, determine scope, and restore clean copies?

### 1.1. Assume breach in Zero Trust

Zero Trust eliminates default trust based solely on network location, past access, or a device residing on an internal network. Access decisions must rest on identity, device or workload state, requested resource, policy, and appropriate risk signals. Permissions must be scoped to need and re-evaluated when context changes.

Assume breach adds a consequence-focused perspective: even when an identity or component passes an authentication step, it could still be compromised. Thus, successful authentication does not grant unlimited access, and an internal network zone should not serve as a broad trust zone.

| Traditional trust-zone thinking | Zero Trust and Assume breach thinking |
| --- | --- |
| Devices entering the internal network are trusted more by default | Network location grants no automatic privileges; each request is evaluated by identity, resource, and policy |
| One successful login opens a broad access session | Permissions are bounded to needed applications, data, actions, and duration |
| Servers in the same subnet can communicate broadly | Communication flows are explicitly permitted; segmentation restricts lateral movement |
| Focuses primarily on preventing initial intrusion | Combines prevention, detection, containment, response, and recovery |
| Rarely re-reviewed after permissions are granted | Re-evaluates permissions and context upon risk signals or state changes |

### 1.2. Assume breach does not replace prevention

Organizations still need vulnerability patching, MFA, endpoint protection, encryption, secure coding, identity management, and other defensive measures. Assume breach tests whether the remaining control layers have enough strength to limit consequences if one preventive measure fails.

Focusing only on post-breach detection while neglecting prevention accepts unnecessary incidents. Conversely, focusing solely on prevention means a single flaw can cause massive damage because the system is unprepared for circumvention.

## 2. Security objectives when assuming an initial compromise

Assume breach shifts focus from "how do we keep everyone out?" to a fuller set of questions: "if a subject gets in, what can they do, when are they detected, how are they constrained, and how does the system recover?" Common objectives include:

1. **Limit blast radius:** a compromised account or workload must not automatically open paths to the entire environment.
2. **Prevent lateral movement:** restrict using an initial foothold to reach other servers, services, accounts, or data.
3. **Protect critical data and operations:** constrain reading, modifying, deleting, exporting data, and configuration changes to specific privileges.
4. **Detect early enough:** recognize anomalous behavior or policy violations via quality telemetry and actionable alerts.
5. **Isolate and revoke access:** invalidate compromised sessions, tokens, credentials, or connections; isolate devices/workloads safely.
6. **Sustain essential operations:** keep critical functions running or recover to agreed objectives.
7. **Restore a trustworthy state:** recover data, identities, keys, and workloads from clean sources; verify before returning to production.
8. **Produce evidence:** prove these controls operate within the assessed scope, versions, and conditions.

### 2.1. What is blast radius?

*Blast radius* is the scope of assets and operations that can be impacted when a component or identity is compromised. This scope may include numbers of accounts, workloads, systems, tenants, data records, or impacted business processes.

For example, a service account permitted only to read one input-file bucket has a smaller blast radius than an account holding administrative rights over the whole cloud account. If the first account is hijacked, potential damage is confined to a specific resource set. If the second is hijacked, an attacker can alter networks, create new identities, read secrets, and disable logging.

Reducing blast radius is not just splitting subnets. It requires simultaneously constraining identity permissions, data permissions, network flows, administrative rights, secrets, export capabilities, and infrastructure control scope.

## 3. Control layers supporting Assume breach

No single control fulfills this principle alone. A resilient architecture coordinates multiple layers, each with distinct purposes and evidence.

### 3.1. Identity and least privilege access

User identities, service accounts, and workloads form a critical control boundary. Common measures include:

- MFA or strong authentication, especially for administrative privileges and sensitive actions.
- Least privilege by resource and action; avoid shared accounts and permanent admin privileges.
- Temporary privileges (*just-in-time access*) with duration, rationale, and proper approval.
- Dedicated workload identities, short-lived credentials, and rotation/revocation mechanisms.
- Checking device state, identity assurance level, and access context where appropriate.
- Periodic reviews of privileges, dormant identities, and excess permissions.

Assurance must inspect both legitimate grant paths and abuse paths: what a stolen token can do, how long refresh tokens live, how soon revoked privileges take effect, and whether service accounts can use credentials in other environments.

### 3.2. Network segmentation and communication flow control

*Network segmentation* divides systems into zones or communication domains with clear policies. Microsegmentation applies finer limits down to individual workloads or workload groups. The objective is permitting only necessary flows, from the right source to the right target, on the right protocol and port.

For example, a web server can call a business API over a designated port, yet cannot connect directly to an administrative database or backup server. Databases accept connections only from approved workloads. Infrastructure administration travels over a separate access path with strong authentication and logging.

Segmentation is meaningful only when verified in the running environment. A neat network diagram does not prove firewall rules, security groups, service meshes, or network policies are configured right. Test both allowed flows and flows that must be blocked, covering IPv4/IPv6, DNS, management protocols, backup paths, and configuration changes.

### 3.3. Protecting workloads, applications, and secrets

A workload can be exploited via application bugs, dependencies, misconfigurations, or container privileges. Protective layers may include:

- Running processes as non-privileged users; reducing OS capabilities and rights.
- Restricting container rights, filesystems, namespaces, and metadata service access.
- Verifying artifact provenance, signatures, and deployment configurations.
- Managing secrets via dedicated secret systems; avoiding hard-coding and preventing secrets in images, logs, or repositories.
- Constraining workload identity permissions to specific APIs and resources.
- Monitoring process behavior, file modifications, network connections, and anomalous secret access.

If a container is breached, assurance must answer whether an attacker can escape the container, access the node, steal another workload's credentials, or call cluster management APIs.

### 3.4. Protecting data and exfiltration paths

Attackers may not need to take over the whole system; simply reading or exporting valuable data suffices. Control object- and action-level permissions, data classification, encryption, download limits, sharing controls, bulk-access monitoring, and key protection.

Exfiltration paths require dedicated review: export APIs, report queries, temporary download URLs, object storage, backups, snapshots, logs, caches, and support accounts. One well-protected endpoint does not prove other paths are safe.

### 3.5. Telemetry, logging, and detection

Assuming breach only yields operational value when the organization can recognize signs of compromise. Useful telemetry may include:

- Logins, failed authentications, MFA, token issuance and revocation.
- Permission grants, role changes, admin privilege use, and emergency access.
- Sensitive data access, bulk exports, or anomalous cross-tenant behavior.
- Workload-to-workload connections, DNS, outbound traffic, and network policy changes.
- Workload creation, image changes, secret access, and control-plane actions.
- Logging changes, disabled security agents, altered alert rules, or log deletion.

Logs need synchronized clocks, subject identifiers, resources, actions, outcomes, and correlation IDs where appropriate. Protect integrity, access permissions, and retention; avoid recording sensitive data beyond necessity. Alerts must have recipients, handling procedures, and verified end-to-end operability.

### 3.6. Containment, response, and recovery

Detection without the ability to act will not limit damage. Organizations need procedures to:

- Revoke suspected compromised sessions, tokens, keys, or credentials.
- Disable accounts or move accounts into restricted states.
- Isolate risky endpoints/workloads or block threatening network flows.
- Preserve evidence for investigation.
- Determine scope of impact, check for persistence and remaining access paths.
- Recover data and services from clean sources, rotate credentials, and verify configurations before reopening.

Automated actions require guardrails. For example, isolating a database node may stop spread while disrupting service. Procedures must clarify which actions run automatically, which require human approval, how exceptions work, and how to roll back safely.

## 4. Scenario-based verification: from foothold to damage limitation

Assurance should not merely confirm individual controls are turned on. Evaluate assumed attack chains, because attackers typically combine multiple weaknesses to reach objectives.

A sample scenario:

1. An employee is phished for credentials or a login session is stolen.
2. The attacker uses that session to access an internal application.
3. From the application, they attempt to reach other APIs or workloads.
4. They search for secrets, escalate privileges, or move laterally.
5. They access sensitive data, establish persistence, or seek exfiltration paths.
6. The system detects anomalous signals, isolates the account/workload, and initiates investigation.

Every step is an opportunity for one or more controls to block, detect, or reduce impact. Not every step must be blocked; the objective is breaking the attack chain and proving measures are effective.

```mermaid
flowchart TD
    A[Assumed foothold: stolen user session] --> B{Are access permissions restricted?}
    B -->|Yes| C[Access limited to granted apps and resources]
    B -->|No| X[Risk of privilege expansion]
    C --> D{Is lateral movement blocked?}
    D -->|Yes| E[Unauthorized flows denied and logged]
    D -->|No| X
    E --> F{Is anomalous behavior detected?}
    F -->|Yes| G[Revoke session and investigate]
    F -->|No| H[Risk of continued activity]
    G --> I[Contain, scope impact, recover]
    H --> X
```

### 4.1. Scenario A: compromised user account

**Assurance objective:** a compromised account cannot access data or functions beyond granted privileges; the organization can detect and revoke access promptly.

| Stage | Verification question | Evidence to collect |
| --- | --- | --- |
| Login | Are MFA and authentication policies enforced for critical accounts? | IdP config, policy test results, exception list |
| Session use | Are tokens restricted in audience, scope, lifetime, and revocability? | Token config, session lifecycle tests, revocation results |
| App access | Do APIs enforce per-resource and per-tenant authorization? | Unauthorized access tests, code and policy reviews |
| Anomalous behavior | Do bulk accesses or anomalous contexts trigger alerts? | Simulated events, alerts, tickets, and handling times |
| Response | Can sessions be invalidated and re-login blocked with exposed credentials? | Exercise results, audit trails, revocation confirmation |

Note that MFA does not solve every session-hijacking case. Attackers can steal cookies or tokens after a user authenticates. Therefore, inspect session protection, contextual token binding, behavioral detection, privilege limits, and revocation capability.

### 4.2. Scenario B: compromised workload

**Assurance objective:** a breached workload cannot freely access other systems, fetch broad secrets, or exfiltrate unauthorized data.

| Stage | Verification question | Evidence to collect |
| --- | --- | --- |
| Runtime | Does the workload run with minimal OS privileges and restricted config? | Manifests, runtime policies, config scan results |
| Workload identity | Are credentials short-lived and scoped strictly to required APIs? | IAM policies, token claims, privilege tests |
| Network | Can the workload connect to destinations outside the allowlist? | Network policies, flow logs, negative connectivity tests |
| Secrets | Can the workload read another app's secrets? | Secret manager policies, unauthorized access tests, audit logs |
| Detection | Are anomalous processes or connections recorded? | Telemetry, alert rules, exercise results |
| Containment | Can the workload be isolated while preserving evidence and restoring service? | Exercise scenarios, timelines, post-mortem records |

Do not conclude a workload is safe solely because a container runs non-root. Inspect capabilities, mount permissions, host namespaces, management sockets, service accounts, metadata endpoints, secrets, and actual network flows.

### 4.3. Scenario C: compromised administrative account

**Assurance objective:** admin privileges are narrowly scoped, monitored, revocable, and prevent a single account from disabling all defense layers undetected.

Questions to verify:

- Are administrative accounts separated from daily work accounts?
- Are administrative privileges time-bounded and task-scoped?
- Do changes to IAM, network, logging, and backup policies require approval or independent verification?
- Are alerts raised on new principal creation, privilege elevation, logging shutdown, backup deletion, or key changes?
- Are emergency (*break-glass*) accounts protected, monitored, and reviewed after use?
- Is there a way to recover administrative control if the IdP or primary admin account is compromised?

For accounts able to alter the control plane, inspect independent protection mechanisms and store logs beyond the reach of privileges that could delete them. If the same privilege can both cause an incident and erase all evidence, assurance must flag this concentration of risk.

## 5. Designing Assume breach tests

A good test begins with objectives and safety bounds, not attack tools. Tests can include architecture reviews, configuration checks, permission tests, event simulations, purple-team exercises, tabletop drills, or authorized red-team exercises.

### 5.1. Defining scope and rules of engagement

Before testing, define:

- In-scope systems, tenants, environments, workloads, and identities.
- Assumed scenarios and verification objectives.
- Permitted actions, prohibited actions, and load limits.
- Test data, protection of real data, and emergency stop procedures.
- Points of contact, test windows, notification and unexpected-incident handling processes.
- Evidence to collect and secure storage locations.

Testing in production requires approval and appropriate impact controls. Prefer representative environments or synthetic test data whenever possible. Never allow test activities to cause unauthorized access to real data, service outages, or third-party impact.

### 5.2. Building a verification matrix

| Scenario | Expected control | Verification test | Outcome to observe |
| --- | --- | --- | --- |
| Stolen user session | Resource-scoped access, session limits, revocation | Use a restricted test identity; attempt access to out-of-scope resources | Unauthorized request denied; session revocable; event logged |
| Compromised workload | Workload identity, least privilege, network policy | Use a test workload to call unauthorized services | Connection or API denied with appropriate telemetry |
| Lateral movement | Segmentation and flow allowlists | Test unapproved connection flows in test environment | Unauthorized connection cannot establish; flow recorded |
| Anomalous data export | Export limits, authz checks, behavioral detection | Simulate export volume using test data | Behavior restricted or alerted per policy |
| Disabling logging | Config protection and change monitoring | Simulate an authorized privilege change in test environment | Action controlled; alert reaches independent recipient |
| Revoked credentials | Token/secret revocation and permission updates | Use test credentials after revocation | Credentials lose access within defined threshold |
| Post-breach recovery | Clean backups, rebuild process, and verification | Rehearse scenario-based recovery | Services recover within RTO/RPO; configs and identities verified |

Results must clearly distinguish: **control prevented the action**, **control detected but did not prevent**, **control failed**, or **insufficient data to conclude**. An alert firing after test data was already accessed proves detection capability, not prevention.

### 5.3. Measuring time and blast radius

For each scenario, record:

- Time from test action until event collection.
- Time from event until actionable alert.
- Time from alert until on-call acknowledgement.
- Time to revoke session or isolate component.
- Number of resources and identities reachable from the foothold.
- Number of unauthorized flows blocked, unexpectedly allowed, or untested.
- Actual recovery time and data loss compared to targets.

Timelines must use synchronized clocks and consistent start/end definitions. For example, *time to contain* may measure from event confirmation until the account or workload can no longer perform dangerous actions. If teams calculate differently, metrics cannot be compared.

## 6. Architecture example: limiting impact in a multi-tenant platform

Suppose a SaaS platform runs on Kubernetes serving multiple organizations. Key components include:

- Users sign in via an Identity Provider (IdP).
- API gateway validates tokens and forwards requests to business services.
- Workloads use dedicated identities to call databases and object storage.
- Network policies constrain communication across namespaces and workloads.
- Secret manager issues scoped credentials.
- Centralized telemetry collects audit logs, network flows, and runtime alerts.
- Backups are managed with identities and privileges separate from production workloads.

```mermaid
flowchart TB
    U[Users / devices] --> I[Identity Provider]
    I --> P[Policy Decision Point]
    U --> E[Policy Enforcement Point / API Gateway]
    P --> E
    E --> A[Workload API]
    A --> D[(Tenant-scoped Database)]
    A --> O[(Object Storage)]
    A --> S[Secret Manager]
    A -. telemetry .-> T[Logging and Detection]
    D -. audit .-> T
    O -. audit .-> T
    N[Network Policy / Segmentation] -. restrict flows .-> A
    N -. restrict flows .-> D
    T --> R[Alerts and Incident Response]
    R --> X[Revoke privileges / Isolate / Recover]
    B[Backups with separate privileges] --> X
```

This diagram illustrates the concept only. A real system may deploy multiple policy enforcement points at gateways, service meshes, workload agents, or data layers. Crucially, policy enforcement must cover actual access paths with evidence that it cannot be bypassed.

### 6.1. Building a verification scenario

Assume an API pod is exploited via an input-handling flaw. The assurance team deploys a test workload in a representative namespace and verifies:

1. The pod runs with minimal OS privileges; no unnecessary host or management socket access.
2. Workload identity is permitted to read only the required group of secrets.
3. The pod cannot connect directly to another tenant's database or the Kubernetes control plane.
4. APIs still enforce tenant and per-resource authorization even when requests come from a valid workload.
5. Anomalous secret reads and non-allowlisted network flows generate traceable telemetry.
6. Operations can isolate the pod, revoke its identity, and redeploy from a verified image.
7. Data recovery procedures do not rely on the compromised workload's credentials.

If the pod can read secrets across multiple services, that proves a larger blast radius than intended. If network policies block connections without logging events, prevention may work in that scenario while investigative capability is lacking. If alerts fire without recipients, detection control is operationally incomplete.

### 6.2. Illustrative network policy

The following Kubernetes `NetworkPolicy` illustrates permitting the API pod to receive traffic only from the gateway namespace and egress only to DNS and the selected database. This is a simplified sample; labels, selectors, ports, and support depend on the CNI and actual cluster configuration.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: document-api-restricted
  namespace: tenant-services
spec:
  podSelector:
    matchLabels:
      app: document-api
  policyTypes:
    - Ingress
    - Egress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              role: gateway
          podSelector:
            matchLabels:
              app: api-gateway
      ports:
        - protocol: TCP
          port: 8080
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              role: data
          podSelector:
            matchLabels:
              app: document-db-proxy
      ports:
        - protocol: TCP
          port: 5432
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
```

Merely applying YAML does not prove the policy is in effect. Verify the CNI enforces `NetworkPolicy`, workloads cannot alter their own labels, DNS is appropriately constrained, other egress paths are blocked, and no other policies widen access unexpectedly. Also assess access from nodes, host networks, service meshes, proxies, and administrative paths.

## 7. Building an assurance case for Assume breach

An assurance case structures conclusions into claims, arguments, and evidence. It helps assessors understand why the organization believes the system can limit the consequences of a breach point.

### 7.1. High-level claim and subclaims

Example high-level claim:

> **CLM-AB-01:** Within the assessed service scope and version, compromise of a single user or workload identity does not automatically permit unrestricted access to other resources; dangerous behaviors within defined scenarios can be detected, handled, and recovered per approved criteria.

This claim should be decomposed, for example:

- `CLM-AB-01A`: Identities and permissions are restricted by resource, action, and duration.
- `CLM-AB-01B`: Workload-to-workload communication flows are restricted by policy.
- `CLM-AB-01C`: Access to data and secrets is scope-controlled.
- `CLM-AB-01D`: Telemetry and alerts cover behaviors in the scenarios.
- `CLM-AB-01E`: The organization can revoke access, isolate components, and recover within defined objectives.

```mermaid
flowchart TD
    C[CLM-AB-01: Limit consequences of a breach point]
    C --> A[CLM-AB-01A: Identity permissions restricted]
    C --> B[CLM-AB-01B: Workload flows restricted]
    C --> D[CLM-AB-01C: Data and secrets protected]
    C --> E[CLM-AB-01D: Detection effective]
    C --> F[CLM-AB-01E: Containment and recovery achievable]
    A --> X1[Policies and permission tests]
    B --> X2[Network policies and flow tests]
    D --> X3[Data access tests and secret audits]
    E --> X4[Telemetry, alerts, and drills]
    F --> X5[Revocation, isolation, and restore exercises]
```

### 7.2. Sample evidence register

An evidence register can use the following structure. Values in angle brackets are placeholders for real data, not verified results.

```yaml
assurance_case:
  id: CLM-AB-01
  claim: "Single breach point is contained within assessed risk scope"
  scope:
    service: "<service-name>"
    environment: "<environment>"
    release: "<release-id>"
    workloads: ["<workload-a>", "<workload-b>"]
  scenarios:
    - "compromised-user-session"
    - "compromised-workload"
    - "compromised-admin-identity"
  subclaims:
    - id: CLM-AB-01A
      subject: "identity-and-least-privilege"
      evidence:
        - "<iam-policy-review>"
        - "<token-revocation-test>"
    - id: CLM-AB-01B
      subject: "segmentation-and-lateral-movement"
      evidence:
        - "<network-policy-review>"
        - "<negative-connectivity-test>"
    - id: CLM-AB-01C
      subject: "data-and-secret-access"
      evidence:
        - "<data-access-test>"
        - "<secret-manager-audit>"
    - id: CLM-AB-01D
      subject: "detection-and-telemetry"
      evidence:
        - "<alert-exercise>"
        - "<log-integrity-check>"
    - id: CLM-AB-01E
      subject: "containment-and-recovery"
      evidence:
        - "<isolation-exercise>"
        - "<restore-test>"
  open_findings: ["<finding-id-if-any>"]
  assumptions: ["<explicit-assumption>"]
  residual_risks: ["<residual-risk>"]
  assessed_by: "<reviewer>"
  assessed_at: "<timestamp>"
  decision: "<accepted-rejected-or-pending>"
```

Registers should point to accessible, inspectable source artifacts such as policy versions, commits, deployment configs, test runs, logs, tickets, and exercise reports. Do not merely write "checked" or attach screenshots lacking scope, timestamp, and version information.

### 7.3. Evidence quality criteria

- **Scenario-relevant:** evidence ties to the foothold and behavior being evaluated, not an unrelated generic check.
- **Properly scoped:** covers access paths, identities, workloads, and data within the claim; clearly notes exclusions.
- **Version-accurate:** identifies commit, image digest, policy version, configuration, and tested environment.
- **Repeatable:** documents test data, execution steps, conditions, results, and executor/system.
- **Appropriately independent:** high-risk areas should have independent reviews or verification methods distinct from what generated the control.
- **Current:** evidence must be re-evaluated after significant changes to identities, networks, workloads, data, cloud policies, or threat models.
- **Includes adverse outcomes:** records failed tests, missed alerts, exceptions, and open findings.

A policy review confirming declarative configuration does not replace actual flow testing. An alert test proving the pipeline sends an alert in one test case does not prove every dangerous behavior is detected. State the limitations of each evidence type.

## 8. Metrics for tracking resilience

Metrics help track trends, yet must bind to definitions, denominators, scopes, and targets. Never turn them into a single score representing overall security posture.

| Metric | Meaning | Interpretation and limitations |
| --- | --- | --- |
| **MTTD** (Mean Time to Detect) | Average time from a defined compromise event to detection | Must define start point; depends on telemetry quality and observed event scope |
| **MTTC** (Mean Time to Contain) | Average time to limit or isolate an incident after confirmation | Must specify where "contained" means dangerous behavior was blocked |
| **Time to revoke** | Time from revocation request until tokens/credentials stop working | Measure across actual auth paths and caches, not just API success responses |
| **Attack path coverage** | Ratio of critical scenarios or attack paths verified | Denominator must derive from threat model; high test counts do not ensure high-risk coverage |
| **Segmentation escape attempts blocked** | Unauthorized flows blocked within the test suite | Record untested flows and unexpectedly allowed flows too |
| **Alert actionability** | Ratio of test alerts routed to right responders and acted upon per process | An alert generated but unreceived or unhandled is an incomplete operational outcome |
| **Recovery against RTO/RPO** | Recovery results vs. target time and data loss bounds | Valid only when actually testing restoration from backups and clean sources |
| **Excessive privilege** | Identities holding privileges exceeding defined need | Classify by sensitivity, duration, and exploitability |

For instance, "95% of alerts generated within 5 minutes" does not indicate whether alerts were accurate, received by on-call staff, or helped isolate the incident. "100% of tested flows blocked" is likewise meaningless if the threat model omitted critical access paths. Metrics must be read alongside qualitative findings and test evidence.

## 9. Integrating Assume breach into development and operations

Assume breach must appear across design, deployment, and operations—not merely as an annual security drill.

| Phase | Activities | Output evidence |
| --- | --- | --- |
| Design | Threat modeling assuming identities, devices, or workloads may be compromised; define target blast radius | Threat model, trust boundaries, data flows, and segmentation requirements |
| Development | Review permissions, token handling, secrets, API authorization, and logging | Code reviews, permission tests, secret scans, and check results |
| Build | Inspect images, dependencies, configurations, and provenance | SBOMs, scan results, image digests, and attestations if applicable |
| Deployment | Check IAM, network policies, runtime policies, logging, and guardrails | Policy-as-code results, deployment evidence, actual configurations |
| Operations | Monitor identities, workloads, network flows, data, and control-plane changes | Logs, alerts, tickets, dashboards, and telemetry health checks |
| Exercises | Simulate footholds, lateral movement, revocation, and recovery within approved scope | Scenarios, timelines, results, findings, and lessons learned |
| Post-incident | Scope blast radius, recover, update threat models and controls | Incident reports, remediation evidence, and residual risk decisions |

### 9.1. Embedding checks in CI/CD

Several checks can be automated in pipelines:

- Policy-as-code detecting overly broad IAM permissions or improper network configs.
- Inspecting images and workload security contexts before deployment.
- Testing API authorization and cross-tenant access.
- Verifying secrets do not reside in source, images, or artifacts.
- Checking mandatory logging, audit, and alert configurations.
- Detecting drift between declarative configurations and deployed environments.

Pipelines can block releases when critical conditions fail—for example, a new workload requesting cluster-admin rights without approval. However, pipelines check only written rules and visible data. Periodically test the pipelines, policies, and drift detection themselves.

### 9.2. Maintaining evidence after changes

When roles, token lifetimes, service meshes, network policies, secret managers, clusters, logging pipelines, or backups change, related claims may become invalid. Teams need to define which changes trigger re-testing and link fresh evidence to deployed versions.

Do not cite old pentest or drill results to assert that a changed architecture maintains the same protection level. Evidence must reflect current state or clearly explain why tested portions remain unaffected.

## 10. Common mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Thinking Assume breach means skipping prevention | Increases potential intrusion points | Maintain prevention while testing consequence limitation |
| Focusing only on network segmentation | Identity, API, secret, and data permissions may remain too broad | Combine segmentation with least privilege, workload identity, and data access controls |
| Assuming MFA stops all account takeovers | Valid tokens or sessions can be stolen post-authentication | Protect session lifecycles, limit tokens, detect anomalies, and revoke |
| Having logs without a response workflow | Events do not lead to action | Test alert-to-response, recipients, on-call ops, and containment permissions |
| Testing only individual controls in isolation | Misses attack paths chaining multiple weaknesses | Test by attack paths and end-to-end scenarios |
| Generating too many alerts | Critical alerts drown in noise | Measure quality, prioritize by risk, and drill handling capability |
| Assuming declared policies are enforced | Runtime configs or network components may lack enforcement | Test actual behavior for both allowed and blocked flows |
| Automated isolation without guardrails | May cause major outages or destroy evidence | Define automation levels, approvals, exceptions, and rollback steps |
| Having backups without testing restores | Unknown whether data is clean and recoverable | Rehearse recovery, verify integrity, and separate backup privileges |
| Using one metric to claim Zero Trust achieved | Masks scope gaps and assumptions | Use assurance cases, verification matrices, and diverse evidence |

## 11. Assume breach assessment checklist

Before concluding a system can limit consequences from a breach point, review:

- [ ] Are critical assets, trust boundaries, and realistic compromise scenarios defined?
- [ ] Is maximum acceptable blast radius described for key identities and workloads?
- [ ] Are user, admin, and workload permissions bounded by task, resource, and duration?
- [ ] Do sessions, tokens, and secrets have revocation mechanisms; has revocation time been measured?
- [ ] Do network flows and workload communications have clear policies tested in reality?
- [ ] Do APIs and data layers check permissions by object, tenant, and action?
- [ ] Do logs cover key events, have synchronized clocks, and receive protection?
- [ ] Are alerts routed to the right people with rehearsed response procedures?
- [ ] Can accounts, endpoints, or workloads be isolated while preserving evidence?
- [ ] Are recovery workflows from clean sources established; are backups and recovery identities separately protected?
- [ ] Have at least breach-point scenarios aligned with the threat model been tested?
- [ ] Do findings, exceptions, assumptions, and residual risks have owners and approvers?
- [ ] Are reassessment triggers defined for architecture, permission, data, or threat changes?

Checklists are directional tools. Checking all boxes does not automatically prove every attack scenario is mitigated; inspect the scope, quality, and outcomes of evidence behind each item.

## 12. Conclusion

Assume breach requires designing systems with the awareness that an account, device, or workload can be compromised. Consequently, access must be restricted, zones and communication paths controlled, activity observed, dangerous behaviors detected, and the organization capable of isolating, investigating, and recovering.

In security assurance, this principle is verified through concrete scenarios: assuming a breach point, tracing reachable resources, checking preventive and detective layers, measuring revocation/containment times, and verifying recovery capability. Evidence must bind to clear versions, environments, policies, and scope; findings and residual risks must be documented.

**An Assume breach system is not evaluated merely by how many defensive layers it possesses. It must prove that when one layer fails, the remaining layers still contain the impact and enable the organization to restore a trustworthy state.**
