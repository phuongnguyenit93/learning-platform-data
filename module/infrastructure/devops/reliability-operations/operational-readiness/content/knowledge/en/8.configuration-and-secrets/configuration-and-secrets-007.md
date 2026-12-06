# Recording Configuration Changes and Supporting Rollback to Previous Versions

Configuration determines how a service behaves in each environment: endpoints, resource limits, timeouts, feature flags, dependency connections, retry policies, and many other parameters. A small change such as increasing a timeout, switching a database address, or toggling a feature can alter the entire system's behavior. Therefore, before promoting a service to production, teams must prove that configuration changes are traceable, validated, properly approved, and backed by recovery plans when outcomes deviate from expectations.

Rollback capability must be designed alongside configuration management. Teams must know which version is running, which configuration accompanies it, which changes were applied, who executed them, and how to restore a safe state. For secrets, reverting also requires evaluating credential lifecycles, validity periods, and the risk of restoring a revoked credential.

## 1. Distinguishing configuration and secrets

**Configuration** consists of parameters controlling service behavior or connectivity. Examples: hostnames, ports, timeouts, retry counts, feature flags, log levels, pool sizes, request limits, queue names, and resource bounds.

**Secrets** are sensitive information used to authenticate, authorize, or protect data. Examples: passwords, API tokens, private keys, certificate private keys, signing keys, database credentials, and encryption keys. Secrets can be referenced inside configuration, while their actual values must be managed via dedicated protection mechanisms.

| Aspect | Standard configuration | Secret |
|---|---|---|
| Examples | Timeouts, endpoints, feature flags, pool sizes | Passwords, tokens, private keys, credentials |
| Storage | Controlled repository, config store, or IaC system | Access-controlled secret manager or vault |
| Change review | Can inspect value diffs if no sensitive data is present | Review references, permissions, and metadata; never place secret values in diffs or logs |
| Versioning | Store configuration versions and change history | Manage versions/rotation in secret manager with audits and access policies |
| Rollback | Restore previous config revision if still compatible | Restore secret version only if credential remains valid and unrevoked |

Never treat every value inside a config file as safe to commit. Internal endpoints, tenant names, identifiers, and certain parameters can reveal architecture or operational data. Teams must classify data before choosing storage locations and access controls.

### Referencing secrets from configuration

Configuration files should contain names or identifiers referencing secrets, never secret values. Illustrative example:

```yaml
payment:
  endpoint: https://payments.internal.example
  connect-timeout: 2s
  credential:
    secretRef:
      store: production-vault
      key: services/order-api/payment-token
      version: current
```

This is a hypothetical structure for illustration. Field names and reference syntax depend on the platform. Ensure runtime or workload identities only hold read permissions for required secrets in the target environment. Never record tokens, passwords, or private keys in config files, dumped environment variables, command lines, logs, tickets, or screenshots.

## 2. Principles of traceable configuration management

A reliable process ensures the following principles:

- **Authoritative source (source of truth):** each configuration has an official management location and clear owner; avoid independently edited copies.
- **Versioning:** changes are captured as commits, releases, or versions with stable identifiers for comparison and restoration.
- **History and auditing:** track who proposed, reviewed, approved, and applied changes, when, and in which environment.
- **Environment isolation:** development, test, staging, and production have tailored configurations; never share credentials or test defaults with production.
- **Pre-apply validation:** verify schemas, data types, ranges, references, policies, and compatibility.
- **Controlled rollout:** apply changes within bounded scopes with observability and stop conditions.
- **Recovery plans:** identify prior configuration revisions, rollback sequence, recovery criteria, and post-rollback checks.
- **Separate secret management:** store, access, rotate, and revoke sensitive values via controlled systems.

Versioning helps only if versions are reproducible. If a file sits in Git while actual values are manually overwritten in production, the repository no longer reflects running state. Mechanisms must exist to detect and remediate config drift.

## 3. Selecting authoritative sources and management models

Organizations can manage configuration under several models:

- **Configuration as code:** configuration is declared in versioned, reviewed files checked by pipelines.
- **GitOps:** repositories declare desired state; controllers reconcile actual state and synchronize per policy.
- **Configuration management system:** dedicated system storing values, distributing per environment, and supporting audits.
- **Secret manager:** stores secrets, managing versions, access policies, rotation, and auditing separately.

A system may combine models. For example, Git stores non-sensitive configurations and secret identifiers; a secret manager holds credential values; deployment pipelines reference designated versions or aliases per policy.

### Defining owners and change permissions

For each configuration group, clearly specify:

- Business or technical owner accountable for semantics and values.
- Teams authorized to propose and review changes.
- Individuals or mechanisms authorized to approve production changes.
- Components authorized to apply configuration to runtime.
- Operations teams authorized to read, inspect, and restore state during incidents.

Do not let every engineer edit production directly without appropriate controls. Access permissions must follow least privilege, be role-based, and be audited. Emergency access requires a reason, time limit, logging, and post-use review.

## 4. Separating configuration by environment

Each environment has distinct purposes, data, and access boundaries. Teams should clearly define:

- **Development:** supports rapid development; may use mocks or test services.
- **Test/QA:** supports functional, integration, and regression testing with controlled data.
- **Staging/pre-production:** mirrors production closely enough to validate configs, load, connectivity, and deployment procedures.
- **Production:** serves real users using approved endpoints, quotas, permissions, secrets, and protection policies.

Parameters can differ across environments, yet structure and validation rules should stay consistent. For instance, production may use a larger pool than staging, provided it stays within validated capacity. Staging endpoints must never silently act as defaults when a production config variable is missing.

### Avoiding dangerous default configurations

Defaults such as `debug=true`, overly verbose log levels, disabled TLS verification, unbounded retries, admin privileges, or sandbox endpoints create risk if accidentally active in production. For critical parameters, require explicit values or enforce safe defaults.

Pipelines must verify target environment, namespace/account, region, service identity, and secret references before applying. A technically successful deployment pointing at another environment's database or vault remains a severe failure.

## 5. Recording a configuration change

Each change needs a record sufficient for others to understand its purpose, scope, risk, deployment method, and recovery path. You can use change requests, pull requests, deployment records, or an organizational change management system, provided details are linked and traceable.

### Recommended record fields

| Field | Content |
|---|---|
| Change ID | Unique identifier for the change |
| Service and environment | Service, namespace/account, region, and target environment |
| Versions | Current and target commit, release, config bundle, or version |
| Purpose | Problem being solved or desired outcome |
| Scope | Affected parameters, components, tenants, or user segments |
| Diff | Before/after values for non-sensitive configs; secrets show only safe references or metadata |
| Risks and dependencies | Impact on SLIs/SLOs, capacity, security, databases, networks, or other services |
| Checks | Schema validation, tests, staging outcomes, policy checks, and verifier |
| Rollout | Timing, sequence, scope, canary/percentage, and executor |
| Rollback | Previous version, trigger criteria, execution steps, estimated duration, and limits |
| Approvals | Reviewers, approvers, exceptions, and risk acceptors if applicable |
| Outcome | Application timestamp, status, post-deploy observations, and evidence links |

Not every change needs the same approval weight. Low-risk, easily reversible changes can follow streamlined paths; changes affecting authentication, data, routing, quotas, or critical functions demand deeper review. Criteria and approval levels must align with organizational policy.

### Diffs must be clear and contextual

A diff alone only shows changed values. Reviewers also need to know why the change is happening, its behavior under normal load and failure, any dependencies needing synchronized updates, and how to verify it. Split large changes into smaller increments for easier review and fault isolation.

For example, raising `connectTimeout` from 1 second to 3 seconds may reduce false timeouts when a dependency slows down, while holding connections and requests open longer. The change record must cite supporting latency data, total deadlines, connection pool bounds, and post-apply alerts to monitor.

## 6. Validation before applying

Validation should span multiple layers, from syntax to live behavior:

1. **Syntax/schema:** files parse cleanly, match schema, and satisfy data types.
2. **Required fields:** mandatory parameters are present; no empty values or placeholders exist in production.
3. **Range/constraints:** timeouts, pool sizes, replica counts, quotas, and limits stay within allowed intervals.
4. **Cross-field validation:** related values are compatible, e.g., min pool does not exceed max pool; retry budgets fit within deadlines.
5. **Reference validation:** endpoints, secret references, certificates, namespaces, and resources exist in the right environment.
6. **Policy/security:** no hard-coded secrets, overly broad permissions, disabled TLS verification, or policy violations.
7. **Compatibility:** application versions, data schemas, APIs, and dependencies understand the new configuration.
8. **Runtime verification:** test startups, health checks, smoke tests, and SLI checks in staging or canary.

Pipelines should halt when validation detects critical errors. Never silently swap invalid values for defaults or ignore unclear warnings. If a check is waived, the change record must document the justification and authorized approver.

## 7. Detecting and handling configuration drift

**Configuration drift** is divergence between desired configuration state in the source of truth and actual running state. Drift can stem from manual production edits, outdated pipelines, out-of-sync controllers, provider changes, or emergency fixes never merged back into the repository.

Drift complicates investigation and rollback: teams may think version A is running while a subset of instances received value B. It can also cause behavioral differences across replicas, triggering errors only on part of traffic.

### Detecting drift

- Compare desired state with live state periodically or after every deployment.
- Tag metadata, metrics, or startup logs with config versions/hashes to identify which configuration instances use.
- Monitor out-of-band modifications via cloud, cluster, and configuration store audit logs.
- Alert when replicas within one rollout run unexpected configuration versions.
- Periodically reconcile critical endpoints, quotas, IAM policies, network policies, and feature flags.

### Handling drift

When divergence appears, first determine its origin and impact. Do not blindly overwrite live state before understanding why it differs from desired state, especially if an emergency fix is actively protecting the service. After verification, either codify legitimate changes into the source of truth or restore desired state via controlled workflows. Record decisions and evidence to prevent recurring drift.

## 8. Managing secrets, rotation, and revocation

Secrets have their own lifecycle: creation, distribution, usage, rotation, revocation, and expiration. Changes to secret references or versions must be managed alongside application configuration.

### Protection principles

- Store secrets in a secret manager/vault; never commit values into Git, images, manifests, or docs.
- Grant access via workload identity and least privilege; avoid credentials shared across services.
- Restrict read and administrative permissions; enable auditing for viewing, creating, changing, and deleting.
- Encrypt at rest and in transit; protect management keys and break-glass workflows.
- Keep secrets out of logs, traces, exceptions, telemetry labels, shell history, and pipeline outputs.
- Use short-lived secrets or dynamically issued credentials when supported.
- Maintain procedures to detect leaks, revoke, and replace immediately when needed.

### Rotation is not synonymous with rollback

During credential rotation, old secret versions may be revoked or invalidated. If an application fails post-rotation, pointing back to the old version may fail or re-expose a compromised credential. A safer approach typically involves:

1. Creating a new credential with appropriate permissions.
2. Updating the secret manager and verifying workloads can read the new version.
3. Deploying configuration referencing the new credential in a controlled manner.
4. Verifying connectivity and monitoring authentication errors.
5. Revoking the old credential once consumers have migrated and transition windows close.
6. On failure, issuing a fresh replacement credential or executing an approved recovery procedure; never assume re-enabling a revoked credential is viable.

For systems supporting two simultaneous credentials, use an overlap period to avoid downtime. Record overlap duration, migrated consumers, and revocation timing. For certificates, validate chains, SANs, expiry, trust stores, and reload capability before revoking old certificates.

## 9. Designing configuration rollback

Rollback means returning a service to a known-safe state after a change causes unintended impact. For configuration, that state is usually the previous version of a config bundle or parameter set. Yet not every change can be undone simply by checking out an older commit.

### Conditions making rollback feasible

- Knowing exact prior and currently running configuration versions.
- Having immutable artifacts or configuration snapshots available to restore.
- Confirming the running application can parse the older configuration.
- Confirming the older configuration remains compatible with current APIs, schemas, databases, and dependencies.
- Confirming prior secret references remain valid, or having replacement credential issuance ready.
- Having permissions and tooling to apply rollback even if the primary pipeline or control plane fails.
- Having clear owners, trigger conditions, and post-recovery verification steps.

### Configuration rollback vs. application rollback

Applications and configurations must be managed as compatible pairs. Deploying a new app with old config, or rolling back an app after config schemas changed, can prevent startup. Each release should document compatible application and configuration versions.

For dynamic configs reloaded without restarts, know when each instance receives new versions and how to bring all instances back to the same version. For startup-only configs, rollback may require restarting or re-rolling instances. Test both paths.

### When roll-forward is safer than rollback

If a change created irreversible state, or the older version is no longer compatible, fixing forward with a new change (roll-forward) can be safer. Examples include revoked old credentials, expanded schemas holding new data, or security policies that must remain enforced. Roll-forward decisions need documentation, risk-appropriate approvals, and data recovery plans if needed.

## 10. Changes requiring extra care

### Endpoint or DNS changes

Changing hostnames, IPs, ports, certificates, or routing affects DNS caches, connection pools, firewalls, service discovery, and clients. Rolling back a config file does not guarantee DNS caches or open connections disappear immediately. Plan transition periods, test both endpoints where applicable, and verify certificates.

### Timeout, retry, and pool changes

Increasing timeouts holds requests and connections longer; increasing retries can amplify load; raising pool sizes can exceed database or NAT limits. Change records must note impacts on deadlines, concurrency, downstream capacity, and tracked metrics.

### Feature flag changes

Feature flags toggle functionality rapidly yet still require owners, scopes, expirations, and audits. Clean up obsolete flags to retire stale code paths. For flags impacting data or transactions, disabling a flag may not undo transactions already written.

### Schema and migration changes

Rolling back configuration does not undo database migrations. Use the expand-and-contract pattern when multi-version compatibility is required:

1. Expand schemas so both old and new versions understand them.
2. Deploy applications compatible with reading/writing both old and new structures.
3. Shift traffic and verify data integrity.
4. Remove old fields or structures only after all consumers have migrated and a recovery plan exists.

Destructive migrations require backups, tested restores, and dedicated plans. Never treat running reverse migrations as a default rollback.

## 11. Change and rollback workflow

Reference workflow:

```mermaid
flowchart TD
    A[Propose config change] --> B[Create change record and version]
    B --> C[Review diff, risks, and secret references]
    C --> D[Validate schema, policy, and compatibility]
    D --> E{Checks pass?}
    E -->|No| F[Revise change or reject]
    F --> B
    E -->|Yes| G[Approve by risk level]
    G --> H[Apply to staging/canary]
    H --> I[Observe SLIs, logs, and alerts]
    I --> J{Within thresholds?}
    J -->|Yes| K[Expand rollout and record version]
    J -->|No| L[Halt rollout and evaluate]
    L --> M{Rollback safe?}
    M -->|Yes| N[Restore known-good version]
    M -->|No| O[Roll-forward or dedicated recovery procedure]
    N --> P[Verify and log audit]
    O --> P
    K --> Q[Close change record]
    P --> Q
```

Steps can be automated inside pipelines, GitOps controllers, or configuration management systems. However, stop conditions, approval authority, and risk handling must be defined upfront.

### Rollback trigger conditions

Do not wait for a complete service outage. Trigger a rollout halt or rollback when:

- Error rate, latency, or availability breaches defined thresholds within the observation window.
- SLIs/SLOs or error budget burn exceeds acceptable rates.
- Authentication errors, timeouts, connection resets, or queue lag spike abnormally.
- Health checks, smoke tests, or business checks fail.
- Instances diverge on inconsistent config versions or config drift exceeds thresholds.
- Secret exposure, overly broad permissions, or security policy violations emerge.
- Data, transactions, or business behavior become incorrect.

Thresholds should anchor to baselines and service criticality. A single warning may trigger a rollout pause and investigation; a severe breach may mandate immediate rollback per runbook.

## 12. Executing and verifying rollback

A sound rollback follows explicit steps:

1. **Halt expansion:** pause rollout or freeze subsequent changes to bound blast radius.
2. **Capture current state:** record app version, config version, secret references, environment, and affected instances.
3. **Assess compatibility:** confirm the prior version stays compatible with current schemas, dependencies, and data state.
4. **Restore:** apply the known-good artifact/version, or execute roll-forward if rollback is unsafe.
5. **Synchronize instances:** ensure all replicas converge on the target state; restart/reload as required.
6. **Verify functionality:** run smoke tests and representative transactions; confirm dependency connectivity and access rights.
7. **Monitor:** compare error rates, latency, availability, queue lag, auth failures, and relevant SLIs against baseline.
8. **Record:** document timestamps, executor, before/after versions, outcome, and any manual interventions.
9. **Post-incident follow-up:** file action items, update runbooks, and define conditions for retrying the change.

Rollback succeeds only when the service returns to healthy operation and data remains accurate. A pipeline reporting "deploy previous version succeeded" proves only that deployment steps completed, not that business flows recovered.

## 13. Example change record

Suppose a team adjusts the timeout when calling Inventory Service from 800 ms to 1,200 ms based on observed latency distributions. Illustrative record:

| Field | Illustrative value |
|---|---|
| Change ID | CFG-2026-041 |
| Service | Order API |
| Environment | Production, 10% canary traffic |
| Previous version | Config bundle `order-api-prod-42` |
| New version | Config bundle `order-api-prod-43` |
| Change | `inventory.readTimeout`: 800 ms → 1,200 ms |
| Purpose | Reduce false timeouts for inventory requests experiencing high tail latency |
| Risk | Requests hold connections longer; increases pending request counts if downstream slows |
| Validation | Schema validation, load test, end-to-end deadline and connection pool checks |
| Monitoring | p95/p99 latency, timeout rate, active connections, retry rate, and Inventory SLI |
| Rollback | Restore bundle `order-api-prod-42` if error rate or saturation breaches thresholds |
| Owner | Service owner and designated on-call in the change system |

If canary telemetry shows rising p99 latency, active connections nearing limits, and breached error rates, the team halts rollout. Before rolling back, they confirm the older config bundle remains compatible with the current application version and endpoints. After restoring, they run smoke tests, observe SLIs, and log results in the change record.

IDs and values above are hypothetical, not live production configurations.

## 14. Use in Operational Readiness Review

In ORR, teams must demonstrate that production configuration is traceable and changes are controlled. Questions to answer:

- What is the authoritative source for each config group? Who owns it and who has change permissions?
- Can running configuration be traced back to a specific commit, release, or config version?
- Are out-of-band modifications and config drift detected?
- Are environments isolated; do endpoints, accounts, namespaces, and secret references match targets?
- Does validation verify schemas, ranges, policies, compatibility, and required fields?
- Are secrets stored in a secret manager with least privilege, auditing, rotation, and revocation?
- Do change records contain purpose, scope, diffs, risks, tests, approvers, and outcomes?
- Can rollback still run if the primary control plane or pipeline fails?
- Are older configurations compatible with current app versions, schemas, and data state?
- Are stop thresholds, rollback triggers, runbooks, and decision authorities clear?
- Has rollback been tested with evidence proving SLI and business flow recovery?

Evidence can include repositories and commits, config versions/hashes, pull requests, change records, audit logs, pipeline validations, policy reports, secret manager metadata, rotation records, drift reports, rollout logs, rollback drills, and post-recovery dashboards. Never include secret values in ORR packages; provide identifiers, version metadata, and access control evidence only.

If rollback has never been tested, prior versions are non-reproducible, or old credentials were revoked without replacement procedures, document the gap explicitly. Depending on impact and criticality, this can be a release blocker.

## 15. Common mistakes

- **Assuming a config file in Git means production is controlled:** live state may have been manually edited and drifted from the repository.
- **Putting secrets into the same config file for convenient versioning:** secret values leak via Git history, logs, artifacts, or repo read access.
- **Saving only the new value without tracking previous versions:** teams lose visibility into what state to restore.
- **Treating rollback as merely checking out an old commit:** schemas, data, secrets, feature flags, or dependencies may have changed.
- **Assuming restoring old secrets is always safe:** credentials may be expired, revoked, or compromised.
- **Assuming green pipelines equal safe changes:** technical validation does not replace post-rollout behavioral monitoring.
- **Assuming feature flags guarantee complete rollback:** turning off a flag does not undo data or transactions already committed.
- **Applying identical workflows to every change:** control rigor should scale with risk and policy.
- **Editing production directly without records during emergencies:** emergency changes still require auditing and reconciliation back into the source of truth afterward.
- **Declaring rollback successful when the deploy command exits zero:** verify functionality, SLIs, data integrity, and dependencies.

## 16. Pre-go-live configuration and rollback checklist

1. Does every configuration have a clear source of truth, owner, and version?
2. Is production configuration isolated from staging/test and using safe defaults?
3. Are secrets referenced only from a secret manager, with read permissions and audits verified?
4. Do change records include purpose, scope, diff, risk, validation, rollout, and approvers?
5. Do pipelines validate schemas, ranges, cross-field rules, environments, references, and policies?
6. Are config drift and out-of-band changes detected?
7. Are prior versions reproducible and compatible with current apps, schemas, and dependencies?
8. Do secret rotation and revocation have overlap, verification, and failure-handling procedures?
9. Do rollbacks/roll-forwards have explicit triggers, owners, permissions, and runbooks?
10. Has configuration recovery been tested in a suitable environment with SLIs/business flows verified?
11. Are emergency changes audited and synced back to the source of truth?
12. Is all evidence traceable without exposing secrets?

Recording configuration changes and designing rollback from the start ensures teams know exactly what state a service runs, who is accountable, and how to act when changes cause unexpected impact. Once versioning, auditing, secret lifecycles, validation, and recovery are verified, ORR has solid grounds to approve production deployment and handover.
