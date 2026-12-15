# Configuration Review

Within the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module, this lesson belongs to the **Validation and testing** chapter. It guides how to review system configurations to identify settings that expand the attack surface, grant excessive permissions, or weaken detection and response capabilities. A configuration review must inspect declared configurations, actual effective configurations, and the business purpose of each setting before accepting changes or putting a system into operation.

## 1. What is a configuration review?

A **configuration review** is the systematic evaluation of settings across applications, operating systems, cloud platforms, networks, identities, databases, containers, deployment platforms, and operational tools. Its goal is to determine whether configurations align with security requirements, baselines, architecture, and asset risk.

A configuration may reside in files, environment variables, command-line arguments, database settings, control planes, cloud policies, or administrative UIs. The final configuration used by a system can be composed from multiple layers: default values, config files, environment variables, secret managers, deployment parameters, inherited policies, and runtime changes.

Therefore, reading a single config file is insufficient to conclude a system is secure. Reviewers must understand value sources, precedence order, scope of application, and how to verify effective values.

## 2. Why do misconfigurations expand the attack surface?

A wrong setting can open additional entry points, expose data, or let an identity perform actions beyond its required scope.

| Configuration Group | Example Discrepancy | Risk |
|---|---|---|
| Network | Exposing management ports to the entire Internet | Scanning, brute force, or exploitation of admin services |
| Identity and access | Role with `*` permissions across all resources | Expanded blast radius if credentials are compromised |
| Storage | Bucket or object allowing public read/write | Data exposure or tampering |
| Application | Debug mode, stack traces, or admin endpoints enabled in production | Information disclosure and unintended exposed functions |
| TLS and certificates | Disabling certificate verification or using weak settings | Loss of identity protection and channel integrity |
| Database | Application account holding schema or server admin privileges | Expanded impact if the application is exploited |
| Container and orchestration | Privileged container, host network, or sensitive mounts | Container escape or node access |
| Logging and monitoring | Auditing disabled or logs missing critical events | Difficulty detecting and investigating incidents |
| Secrets | Secrets embedded in images, repositories, or logs | Credentials can be extracted and reused |
| CORS and headers | Allowing broad origins or omitting suitable protective headers | Expanded browser-based access or exploitation |

Not every configuration deviating from a baseline is a vulnerability. Some deviations may be required for business needs or platform specifics. What matters is having justification, an approver, a defined scope, and evidence for the exception.

## 3. Defining scope and configuration sources

Before reviewing, identify assets, environments, versions, owners, and inspection scope. Locate sources that can affect effective configuration:

- Application config files, manifests, lockfiles, and startup flags.
- Environment variables, secret managers, configuration services, and feature flags.
- Infrastructure as Code, modules, templates, and pipeline parameters.
- Cloud policies, security groups, IAM roles, storage policies, and control plane settings.
- OS baselines, packages, service units, host firewalls, and runtime parameters.
- Kubernetes manifests, Helm values, admission policies, namespaces, and service accounts.
- Database parameters, accounts, roles, extensions, and network bindings.
- Reverse proxies, load balancers, API gateways, WAFs, and TLS certificate configurations.
- Logging, alerting, backup, retention, and disaster recovery settings.

Document relationships between source configs and running configs. For example, an environment variable can override a config file value; an organization-level policy can inherit down to a project; a runtime parameter can be altered in the console without updating IaC.

## 4. Establishing security baselines

A baseline is the desired set of configurations for an asset class or environment. Baselines should derive from security requirements, architecture, vendor guidance, internal standards, and risk levels. Benchmarks such as CIS can be referenced where appropriate, after verifying versions, scope, and workload compatibility.

A baseline should specify:

1. Which settings are mandatory, recommended, or not applicable.
2. Desired values and the applicable asset scope.
3. Security rationale and the risks mitigated by each setting.
4. How to collect effective values and how to test them.
5. Exception criteria, approvers, and review timelines.
6. Baseline owner and update cadence when platforms change.

Do not copy one generic baseline across every environment. Development, staging, production, sensitive-data systems, and specialized workloads may require different settings. Every difference must be justified by clear requirements.

## 5. Configuration review workflow

A review workflow can follow these steps:

1. **Define target:** asset, environment, change, or baseline to evaluate.
2. **Collect evidence:** gather source configs, effective configs, versions, and owners.
3. **Compare against baseline:** spot differing values, missing settings, or unmanaged configurations.
4. **Analyze impact:** identify affected assets, entry points, identities, data, and attack paths.
5. **Verify exceptions:** inspect business justification, compensating controls, approvals, and expirations.
6. **Record verdict:** pass, fail, needs investigation, or approved exception per internal criteria.
7. **Track remediation:** assign owner, priority, due date, and fix evidence.
8. **Retest:** verify effective configuration after changes and archive review results.

```mermaid
flowchart TD
    A[Select asset and scope] --> B[Collect source and runtime configs]
    B --> C[Compare against baseline]
    C --> D{Discrepancy found?}
    D -->|No| E[Verify evidence and record PASS]
    D -->|Yes| F[Analyze risk and impact]
    F --> G{Approved exception?}
    G -->|Yes| H[Record exception and expiration]
    G -->|No| I[Create remediation and assign owner]
    I --> J[Apply change]
    H --> K[Re-review on schedule]
    J --> L[Verify effective configuration]
    L --> K
    E --> K
```

## 6. Configuration domains to review

### Network and exposure

Check public IPs, listeners, ports, routes, firewalls, security groups, ingress, egress, DNS, proxies, and network policies. Confirm only required sources can connect and no admin, debug, or database interfaces are overly exposed. Check both IPv4 and IPv6, along with paths through NAT, peering, and load balancers.

### Identity and authorization

Review users, service accounts, roles, policies, group memberships, federation, trust relationships, and credentials. Look for wildcard permissions, unnecessary admin rights, ownerless accounts, long-lived keys, and unused principals. Confirm permissions are scoped by resource, action, tenant, and time.

### Application and API

Check debug modes, admin routes, CORS, security headers, cookies, sessions, request sizes, timeouts, uploads, serialization, error handling, and rate limits. Confirm secrets do not appear in client bundles or logs. Authentication and authorization settings must match endpoints and data classes.

### Data stores and backups

Review network bindings, authentication, database roles, encryption at rest, key management, backup access, retention, replication, and public access. Confirm application accounts hold only required privileges and backups are not exposed to unrelated principals.

### OS, containers, and orchestration

Check running services, packages, patch levels, user privileges, filesystem permissions, container capabilities, privileged mode, host paths, host networks, namespaces, admission controls, and image provenance. Identify settings that could allow containers to affect the host node or other workloads.

### Logging, monitoring, and recovery

Confirm auditing is enabled for sensitive actions, logs have appropriate retention, clocks are synchronized, alerts have owners, and backups are restorable. Never log tokens, passwords, private keys, or personal data beyond necessity.

## 7. Risk-based discrepancy evaluation

A discrepancy must be evaluated by real-world impact, not just by the count of settings differing from baseline. Consider:

- Asset exposure and reachability from the Internet or other tenants.
- Privileges granted by the configuration to users, services, or workloads.
- Sensitivity of affected data and functions.
- Ability to chain the discrepancy with other weaknesses to form an attack path.
- Detectability, blast radius, and duration of existence.
- Whether compensating controls are genuinely deployed and tested, rather than merely documented on paper.

For instance, broad `read` permission on public data may be less severe than `write` permission on a customer data store. A public management port combined with default credentials can create a direct attack path. A non-baseline TLS setting must be judged by data class, peers, and practical downgrade potential.

Classify results per internal criteria, such as critical, high, medium, low, or informational. Document evidence and reasoning so others can reproduce the assessment.

## 8. Example: reviewing cloud storage configuration

A team deploys a bucket to store exported reports. The review finds a bucket policy allowing public read access and the application's service account holding administrative permissions over the entire bucket. Exported files may contain customer data.

**Analysis:** public read exposes data unintentionally; broad admin rights increase blast radius if application credentials are compromised. Effective policies must be checked at the bucket, project/account, and organization levels, alongside public access block settings and signed URL access.

**Remediation:** disable public access per baseline, restrict the service account to read/write only on the required prefix, separate admin permissions for pipelines, enable access auditing, and define retention. If certain files must be shared publicly, use a separate bucket or prefix with approved data and explicit expirations.

Example review checklist:

```text
asset: report-export-bucket
environment: production
data_classification: customer-confidential

check: public_access
expected: disabled
observed: enabled
result: FAIL

check: application_identity
expected: read-write on approved prefix only
observed: bucket administrator
result: FAIL

check: audit_logging
expected: enabled with approved retention
observed: enabled
result: PASS

action: disable public access and narrow application role
owner: storage-platform-team
retest: verify effective policy and access from an external principal
```

This example illustrates how to record results, not a mandatory format for any specific cloud product. When fixing, inspect inherited policies and alternative access paths to ensure public access is genuinely blocked.

## 9. Exception management and configuration changes

Exceptions may be needed when a workload depends on a non-baseline setting. Exceptions must document:

- Specific asset, environment, and setting.
- Current value and desired value.
- Business justification and impact of changing.
- Residual risk and verified compensating controls.
- Owner, approver, and expiration date.
- Conditions triggering re-review or exception revocation.

All changes should be reviewed prior to deployment whenever possible. Inspect diffs, change sources, approvers, blast radius, and rollback plans. For emergency changes, document the reason, implementer, and post-deployment review per procedure.

Manage configurations in Infrastructure as Code or configuration management where appropriate to retain history, review, and reproducibility. Minimize manual console edits; when unavoidable, reconcile declarative sources promptly so subsequent deployments do not overwrite them or introduce drift.

## 10. Evidence and review quality

Review results must be sufficient for others to re-verify. Evidence can include:

- Snapshots of effective configuration, command outputs, or secret-redacted API responses.
- Config files, commits, pull requests, or IaC module versions.
- Baseline version and evaluation rules used.
- Asset, environment, timestamp, reviewer, and accountable owner.
- Access test or policy evaluation results.
- Remediation tickets, exception approvals, and retest evidence.

Never put secrets, tokens, private keys, or personal data in screenshots, tickets, or reports. When evidence about a secret is needed, record only metadata such as secret ID, owner, and rotation status.

Reviews must distinguish `not applicable`, `not checked`, `failed`, and `passed`. Never treat an unchecked item as a pass. If a tool cannot read effective config or lacks permissions, document the limitation and obtain evidence from the owner.

## 11. Testing the configuration review process

Validate review process quality with scenarios:

1. Modify a security group to open an admin port broadly; the review must detect the drift and link it to the asset.
2. Set an environment variable overriding a safe file value; the process must detect the actual runtime value.
3. Create a role with wildcard permissions; the review must identify the principal, resources, and granted actions.
4. Enable debug mode in a production manifest; the pipeline or reviewer must catch it.
5. Create public storage access via inherited higher-level permissions; the review must inspect effective policy.
6. Add a time-bound exception; the system must record owner, approver, and expiration date.
7. Change a setting via console without updating IaC; the process must flag divergence between declared source and runtime.
8. Remediate a finding; retesting must verify both the effective value and actual access path.
9. Supply test evidence containing a dummy secret in a test environment; the reporting workflow must strip or redact sensitive data.

Track the percentage of assets reviewed on schedule, discrepancies by risk level, finding age, overdue exceptions, retest pass rate, and ownerless configurations. Use results to refine baselines and check coverage.

## 12. Configuration review checklist

- [ ] Scope, environments, owners, and review objectives are defined.
- [ ] Both declared and effective configurations have been collected.
- [ ] Baselines have versions, owners, scopes, and clear criteria.
- [ ] Network, identity, application, data store, OS/container, and logging are covered.
- [ ] Discrepancies are linked to assets, data, permissions, and attack paths.
- [ ] Exceptions include justification, compensating controls, approvers, and expiration dates.
- [ ] Configuration changes include diffs, reviews, rollout plans, and rollbacks.
- [ ] Evidence enables reproduction without containing secrets or sensitive data.
- [ ] Results distinguish pass, fail, not checked, and not applicable.
- [ ] Findings include owner, priority, deadline, and retest evidence.
- [ ] Runtime configurations and IaC sources are reconciled.
- [ ] Baselines and review schedules are updated when architecture or platforms change.

## Conclusion

Configuration reviews catch settings that widen the attack surface before they become entry points or privilege amplifiers. Define clear scope, gather effective configurations, compare against baselines, assess impact by asset and data flow, govern time-bound exceptions, and retest after remediation. Clear evidence and periodic reviews keep configurations aligned as systems evolve.
