# Security misconfiguration

## Learning objectives

After this lesson, you can:

- Explain security misconfiguration and distinguish configuration errors from design flaws or programming bugs.
- Identify configurations that expose entry points, broaden permissions, reduce detectability, or break trust boundaries.
- Evaluate configurations across applications, servers, cloud, networks, identities, containers, databases, and third-party services.
- Establish secure baselines, manage changes, and detect configuration drift.
- Prioritize remediation based on reachability, privileges, data, and attack paths that may form.
- Design continuous checks to prevent weak configurations from returning.

## 1. What is security misconfiguration?

Security misconfiguration occurs when a component is deployed with settings that fail to meet the system's security requirements. Configurations may be overly permissive, lack controls, rely on defaults, enable unnecessary features, expose administrative interfaces, disable logging, or permit weak protocols.

Configuration errors can reside in applications, web servers, reverse proxies, operating systems, cloud accounts, IAM, network policies, databases, containers, Kubernetes, CI/CD, secret stores, or SaaS services. A single setting may pose low risk on its own, but when combined with externally reachable assets and high-privilege identities, it can form a severe attack path.

For example, an object storage bucket configured as public can expose data. A security group opening an administrative port to the Internet brings the login interface into the attack surface. A service account with broad administrative permissions can turn a flaw in one workload into control over many resources. A production environment with debugging enabled can leak environment variables, internal paths, or sensitive information in errors.

In the module `SECURITY_SECURITY_DESIGN_ATTACK_SURFACE`, configuration must be treated as a part of the attack surface that changes over time. Asset and entry-point inventory must go hand in hand with inspecting configurations, permissions, data flows, trust boundaries, and the paths that weak settings may open.

## 2. Why do misconfigurations create risk?

Configuration determines which components are reachable, who is allowed to do what, where data flows, how errors are displayed, and which activities the system records. A misconfiguration can:

- **Open additional entry points:** enable unnecessary ports, endpoints, administrative interfaces, or services.
- **Expand privileges:** grant wildcard permissions, admin roles, write access, or cross-tenant access.
- **Weaken authentication:** use default passwords, allow anonymous access, or skip certificate validation.
- **Expose data:** enable public access, directory listing, debug output, or logs containing secrets.
- **Break data protection:** disable encryption, use weak protocols, or set overly broad file permissions.
- **Reduce detectability:** turn off auditing, lack logs, have short retention, or misconfigure time synchronization.
- **Create pivot paths:** allow workloads to access metadata services, internal networks, or unrelated secrets.

Risk does not come merely from an "insecure" value. It depends on asset placement, reachability, protected data, component privileges, and other controls. The same setting may be acceptable in an isolated test environment yet dangerous in production with real data.

## 3. Common misconfiguration categories

| Category | Misconfiguration examples | Primary risk |
|---|---|---|
| Default values | Default accounts/passwords, sample apps, sample keys, shared secrets. | Unauthorized access or initial takeover. |
| Exposed services | Publicly exposed admin ports, debug endpoints, databases, or dashboards. | Increased entry points and scanning exposure. |
| Access control | IAM wildcards, public buckets, overly broad read/write permissions, lack of tenant isolation. | Data exposure or privilege escalation. |
| Authentication | Anonymous access, weak sessions, MFA not required for privileged accounts. | Impersonation or account takeover. |
| Transport security | Weak TLS, unverified certificates, internal HTTP failing to protect sensitive data. | Eavesdropping, tampering, or channel spoofing. |
| Security headers and browser policies | Missing CSP, HSTS, or proper cookie flags; overly permissive CORS. | Increased browser-side attack risk or cross-origin data exposure. |
| Error handling and debugging | Stack traces, debug consoles, verbose errors, or sensitive source maps in production. | Exposure of internal structure, secrets, or implementation details. |
| Files and storage | Directory listing, broad file permissions, public backups, logs containing sensitive data. | Exposure of configuration, data, and credentials. |
| Network segmentation | Flat networks, broad ingress/egress, unrestricted east-west traffic. | Pivoting between workloads and high-value assets. |
| Containers and orchestration | Privileged containers, broad `hostPath` mounts, unnecessary service account tokens, open dashboards. | Container escape or cluster takeover. |
| Databases and caches | Shared admin accounts, public bindings, authentication or encryption disabled. | Unauthorized data access and modification. |
| Logging and monitoring | Auditing disabled, missing correlation IDs, insufficient retention, or overly broad log permissions. | Difficulty detecting and investigating incidents. |

These categories can overlap. For instance, a public database is a network exposure flaw, but if it uses a default admin account, it simultaneously has authentication and privilege management flaws.

## 4. Misconfigurations and attack paths

Do not evaluate a finding solely by setting name. Connect the misconfiguration to specific assets and paths:

1. Identify the asset and its function.
2. Record the current configuration value, desired state, and observed evidence.
3. Identify where subjects can reach the component from.
4. Identify the permissions or data the component provides.
5. Trace pivot steps to subsequent assets.
6. Identify existing controls and where the path can be severed.

```mermaid
flowchart LR
    A[Internet / external source] --> B[Load balancer or API]
    B --> C{Admin endpoint exposed?}
    C -- Yes --> D[Administration or internal service]
    D --> E{IAM role overly broad?}
    E -- Yes --> F[Cloud API / secret store]
    F --> G[Database or object storage]
    C -- No --> X[Entry point restricted]
    E -- No --> Y[Pivot permissions limited]
```

This diagram illustrates a conditional path. When assessing a real system, verify each edge using network rules, routes, IAM policies, access logs, and running configurations. Do not infer that an endpoint is reachable just because it exists in source code.

### Example: public bucket combined with sensitive data

A bucket storing customer exports is configured as `public-read`. The risk path is: Internet → bucket endpoint → data objects → personal information or tokens in files. The entry point is public access; the target asset is the objects; the impact is data exposure. Required controls include blocking public access at the account and bucket levels, restricting policies to specific principals, appropriate encryption, reviewing existing objects, and auditing policy changes.

### Example: workload with an over-privileged service account

A web application is exploited through an application vulnerability. The pod runs with a service account permitted to read secrets across multiple namespaces and modify deployments. The path may be: application weakness → execution inside pod → retrieve workload token → call Kubernetes API → read secrets or modify other workloads. The misconfiguration is not the initial application bug, but it amplifies the impact and expands the intrusion scope.

## 5. Analyzing configurations by architectural layer

### 5.1 Applications and APIs

- Disable debug mode, debug toolbars, test routes, sample endpoints, and detailed stack traces in production.
- Protect administrative endpoints with strong authentication, dedicated authorization, network restrictions where appropriate, and auditing.
- Define CORS based on required origins; do not reflect arbitrary origins or combine wildcards with credentials.
- Set cookie flags `Secure`, `HttpOnly`, and `SameSite` according to authentication flows.
- Apply security headers appropriate to the application, such as Content Security Policy and HSTS when deployment conditions allow.
- Limit request size, timeouts, upload types, rate, and concurrency.
- Ensure errors do not return tokens, secrets, connection strings, sensitive queries, or internal details.
- Check proxy configurations to protect identity headers and client addresses; trust forwarded headers only from authenticated proxies.

### 5.2 Servers and operating systems

- Disable unnecessary services, modules, protocols, and ports.
- Remove sample accounts, sample content, compilers, or unnecessary admin tools on production hosts.
- Apply patches based on exposure and exploitability.
- Use least-privilege file/directory permissions; protect private keys, configs, and logs.
- Restrict administrative logins from public networks; use a bastion or controlled administrative access mechanism.
- Synchronize time so logs and evidence can be correlated.
- Set up auditing, process monitoring, and log forwarding to protected storage.

### 5.3 Cloud and IAM

- Block public access by default for storage and data services; grant exceptions with an owner and expiration.
- Avoid wildcard policies like `*` where actions, resources, and conditions can be scoped.
- Separate permissions for administration, deployment, log reading, and data operations.
- Use roles/workload identities instead of long-lived access keys; limit audience, scope, and lifetime.
- Protect root or break-glass accounts, require strong MFA, and monitor every use.
- Control trust policies between accounts, projects, subscriptions, and tenants.
- Enable control-plane auditing and alert when policies, networks, keys, or public access change.
- Review metadata services and restrict workloads from obtaining node or instance credentials.

### 5.4 Networks and services

- Open ingress only from required sources and ports; do not use `0.0.0.0/0` for administrative ports without approved justification.
- Configure egress based on need to reduce callback or pivot capabilities.
- Separate public subnets, private workloads, the data tier, and the management plane.
- Apply network policies between workloads; do not assume all internal services are trustworthy.
- Protect DNS, service discovery, load balancers, and the control plane.
- Use appropriate TLS across boundaries carrying sensitive data or identities; verify certificates and hostnames.
- Verify reverse proxy, firewall, WAF, and API gateway configurations align with backend service policies.

### 5.5 Containers and Kubernetes

- Run containers as non-root users where possible; avoid privileged mode and host namespaces.
- Drop unnecessary Linux capabilities; use seccomp, AppArmor, or platform-equivalent mechanisms.
- Use a read-only root filesystem when supported by the application; mount volumes only to required paths.
- Do not mount the Docker/container runtime socket into regular workloads.
- Disable service account token automounting if the workload does not need to call the Kubernetes API.
- Create Role/RoleBinding scoped to the required namespace, resources, and actions; restrict broad ClusterRoles.
- Use Pod Security controls, network policies, resource limits, and admission policies.
- Pin images by digest and verify provenance before deployment.
- Separate secrets from images and public manifests; control who can read Secrets and audit access.

### 5.6 Databases, caches, and storage systems

- Do not expose databases or caches directly to the Internet without approved business justification.
- Enable authentication, TLS, and permissions scoped to required databases, schemas, tables, or collections.
- Avoid using a shared admin account for applications; separate migration, runtime, and read-only reporting identities.
- Restrict database network sources and egress; do not allow unrelated applications to connect.
- Encrypt backups and snapshots; restrict export, restore, and sharing permissions.
- Protect query logs and cached data from leaking secrets or personal information.
- Define retention and data deletion per requirements; verify replicas and backups.

## 6. Security baselines and environment-specific configuration

A security baseline is the minimum set of configurations approved by an organization for a given asset or workload type. Baselines help teams know the desired state and detect non-compliant settings.

A quality baseline should state:

- Applicable scope: server type, application, cloud account, cluster, database, or environment.
- Desired values and security rationale for each setting.
- Mandatory settings, recommended settings, and permitted exceptions.
- Owner, baseline version, effective date, and update procedure.
- How actual state is measured and verification evidence.
- How to handle cases where settings cannot be applied due to technical constraints.

Do not use identical configurations across all environments. Development may need debugging or testing tools, but must restrict networks, use synthetic data, and limit permissions. Production must disable debugging, protect real data per policy, and have auditing, backups, and controlled administrative access. Staging should be similar enough to validate policies before production, but must not share production secrets.

Exceptions require justification, scope, an owner, compensating controls, and an expiration date. Indefinite exceptions easily become unreviewed default configurations.

## 7. Infrastructure as Code and preventing configuration drift

Infrastructure as Code (IaC) describes configurations as files that can be reviewed, version-controlled, and automatically checked. It is useful for standardizing baselines, though IaC alone does not guarantee secure configurations.

- Review changes to Terraform, CloudFormation, Helm, Kubernetes manifests, policies, and config files like source code changes.
- Use vetted standard modules/templates; restrict write access to shared modules.
- Run policy-as-code and security checks on pull requests before applying.
- Do not store plaintext secrets in repositories or state files; protect backends/state and plan logs.
- Pin providers, modules, and actions; control sources and versions.
- Use approved deployment environments and short-lived identities.
- Compare actual state with desired state to detect drift.
- Distinguish legitimate drift from emergency changes from unauthorized drift; require updating IaC or reverting per process.

Configuration drift occurs when running state diverges from the baseline or declared configuration. Drift can result from manual actions, console edits, other automation, deployment errors, or attackers. Record the source of change, timestamp, principal, and affected assets for investigation.

## 8. Configuration verification and evidence

Verification results must be sufficient for others to validate. A configuration finding should include:

| Field | Details to record |
|---|---|
| Asset | Asset ID or name, environment, and owner. |
| Configuration item | Setting name, policy, port, role, or related feature. |
| Expected state | Baseline or desired policy. |
| Observed state | Actual value, timestamp, and collection source. |
| Exposure | Accessible from the Internet, internal network, another tenant, or which principal? |
| Attack path | Entry point, pivot steps, privileges, and end-of-path asset. |
| Impact | Affected data, integrity, availability, or privileges. |
| Evidence | Redacted configuration snapshot, policy evaluation, logs, scans, or API responses. |
| Remediation | Required change, owner, deadline, and rollback plan. |
| Exception | Justification, compensating controls, approver, and expiration if applicable. |

Prefer direct evidence from the control plane, configuration APIs, or authenticated agents. Network scans can find open ports but do not always reveal which rule caused the exposure. Standalone screenshots may lack timestamp, account, and context. Combine multiple sources when needed.

## 9. Process for handling a misconfiguration finding

1. **Confirm the asset:** verify exact account, region, cluster, namespace, hostname, and environment.
2. **Collect state:** capture current configuration, the principal that made the most recent change, and access evidence.
3. **Compare against baseline:** identify which settings deviate, the degree of deviation, and any exception rationale.
4. **Map the attack path:** identify entry point, reachability, privileges, data, and pivot steps.
5. **Assess impact:** evaluate confidentiality, integrity, availability, tenants, and blast radius.
6. **Select remediation:** close the entry point, narrow permissions, disable features, protect data, or increase detection.
7. **Controlled change:** review, approve, roll out across environments, and prepare rollback.
8. **Post-change verification:** verify live configuration, test both allowed and denied access, and confirm the application still works.
9. **Monitor recurrence:** add automated checks, drift alerts, and baseline ownership.

If a configuration causes severe exposure, rapid containment may be required, such as temporarily closing an endpoint, blocking public access, or revoking credentials. Record the state before changes and assess service impact to avoid losing evidence or causing unexpected outages.

## 10. Risk prioritization

A misconfiguration should be prioritized based on a combination of factors:

- **Exposure:** is the asset publicly reachable or only from a management network?
- **Exploitability:** does it require an account, special conditions, or user interaction?
- **Privilege:** does the configuration grant read, write, admin, or impersonation rights?
- **Data sensitivity:** does the asset hold public, internal, personal, financial, or confidential data?
- **Attack path:** does the finding open a path to identities, secrets, the control plane, or production?
- **Blast radius:** does one configuration affect a single workload or multiple accounts/tenants?
- **Detection:** are auditing and alerting fast enough to catch abuse?
- **Compensating controls:** are there independent controls reducing likelihood or impact?

For example, an Internet-exposed admin port on a system without MFA and holding administrative rights would be high priority. A suboptimal header on a public informational page may have lower impact, depending on functionality and other controls. Do not rely on a single static score while ignoring attack-path context.

## 11. Continuous testing and monitoring

Configuration checks should run at multiple stages:

- **Pre-merge:** IaC linting, policy-as-code, secret scanning, and review of sensitive changes.
- **Pre-deploy:** verify images, manifests, IAM, networks, secret references, and target environment.
- **Post-deploy:** verify live state, endpoints, security headers, TLS, permissions, and auditing.
- **Periodic:** scan cloud posture, host baselines, containers, databases, and external exposure.
- **On change:** review new accounts, new services, vendors, regions, roles, ports, or public endpoints.
- **Post-incident:** verify configurations were not altered without authorization and inspect assets sharing the same template.

Test cases should include both positive and negative tests:

- Unauthenticated users cannot access administrative endpoints.
- An application principal cannot read out-of-scope buckets or secrets.
- A workload in one namespace cannot call cluster admin APIs unless required.
- Administrative ports are unreachable from the Internet; only jump hosts or management networks are allowed.
- CORS from unapproved origins does not receive credentials or sensitive data.
- Production does not return stack traces or debug metadata.
- Enabling public access, IAM wildcards, or disabling auditing triggers alerts and is blocked by policy if prohibited.
- A manual change outside IaC is detected as drift and attributed to the acting principal.

Monitoring should record configuration changes, not just the final state. A bucket may revert to private after a few minutes, yet data may have been downloaded during the public window. Audit trails reveal who made the change, when, and how long the exposure lasted.

## 12. Common mistakes

| Mistake | Why it is dangerous | How to improve |
|---|---|---|
| Checking only at initial deployment | Settings can change manually or via other automation. | Monitor drift and audit continuously. |
| Sharing one baseline across all environments | Test environments may need different rights than production; secrets and data get mixed. | Build baselines per asset type and environment with controlled exceptions. |
| Relying solely on scanners | Scanners may lack context and miss effective permissions or pivot paths. | Combine inventory, policies, runtime evidence, and attack paths. |
| Quick console fixes without updating IaC | Drift returns on the next deploy and lacks review. | Sync changes into the source of truth and add checks. |
| Disabling features without verifying dependencies | Can cause operational outages or lead teams to re-enable them outside process. | Identify owners, test, roll out, and plan rollback. |
| Assuming a private network is sufficient | Internal workloads can still be compromised or accessed laterally. | Authenticate each workload, segment networks, and apply least privilege. |
| Recording indefinite exceptions | Temporary settings become permanent defaults. | Attach owner, compensating controls, and expiration date. |
| Closing one finding without checking similar paths | Similar configurations may exist across other assets. | Search assets using the same templates, roles, modules, or policies. |

## 13. Security misconfiguration review checklist

- [ ] Assets, environments, owners, and current configurations are identified.
- [ ] Security baselines suited to asset types and environments are approved.
- [ ] Defaults, sample services, debug features, and unnecessary endpoints are removed or restricted.
- [ ] Ingress, egress, ports, and administrative interfaces are open only to required sources.
- [ ] IAM, service accounts, buckets, databases, and secret stores follow least privilege.
- [ ] Authentication, MFA, sessions, TLS, and browser policies are configured per requirements.
- [ ] Files, backups, logs, and storage are not public or overly permissive.
- [ ] Containers and workloads do not run privileged or mount unnecessary host resources.
- [ ] Auditing, monitoring, retention, and configuration change alerts are active.
- [ ] IaC, policy-as-code, and review processes cover critical security changes.
- [ ] Configuration drift is detected, triaged, and linked to a principal/owner.
- [ ] Exceptions have justification, compensating controls, approval, and expiration.
- [ ] Findings are linked to attack paths, impact, and post-remediation verification tests.

## 14. Self-check

**Scenario 1:** An administrative API has no known code vulnerabilities, yet it is exposed publicly and protected only by a password. Is this an attack surface issue?

**Suggested answer:** Yes. The configuration makes the administrative endpoint reachable from the Internet and weakens identity protection. Assess access needs, restrict network access, require MFA, enforce authorization, and enable auditing.

**Scenario 2:** A service account has `*` permissions, but is currently only used to read one bucket. Can the risk be considered low because current behavior is minimal?

**Suggested answer:** No. The policy permits far more actions than needed, so if the workload or credential is compromised, the blast radius can be huge. Restrict actions, resources, and conditions, and verify effective permissions.

**Scenario 3:** A scanner confirms a bucket's configuration is now private. Can the public exposure incident be closed immediately?

**Suggested answer:** No. Check how long it was public, which objects were accessible, audit/download logs, which principal altered the policy, and whether data was accessed. Current state does not prove prior exposure caused no leakage.

**Applied exercise:** Pick an application or cloud workload. List at least ten configurations related to entry points, identity, network, data, logging, and runtime. Compare each configuration against the baseline, record evidence, and draw two attack paths that could form from the findings. Prioritize fixes by exposure, privilege, and impact; define automated checks to prevent drift from recurring.

## Conclusion

Security misconfiguration alters how assets are reached, how privileges are granted, and how data is protected. Effective evaluation connects configuration state to entry points, identities, data flows, and potential attack paths. Baselines, IaC, least privilege, pre/post-deploy checks, and drift detection help maintain a secure state over time; every exception must have an owner, compensating controls, and an explicit expiration date.
