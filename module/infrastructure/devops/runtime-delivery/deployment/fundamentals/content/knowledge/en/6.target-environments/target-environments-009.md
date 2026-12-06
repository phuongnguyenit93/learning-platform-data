# Target Environments

## Detecting Manual Changes and Drift Between Environments and Managed Configuration

A deployment environment is typically created and operated from configuration declared in source code, templates, or configuration management systems. Over time, operators may modify resources directly through admin consoles, CLIs, or APIs to resolve incidents, run experiments, or meet urgent requests. If those changes are not recorded back into managed configuration, the environment's actual state diverges from the state the team expects. This phenomenon is called **configuration drift**.

Drift is more than a mismatch of a single value. It can make staging diverge from production, cause the next deployment to overwrite a hotfix, introduce security vulnerabilities, or make systems difficult to reproduce. To manage deployments reliably, teams must detect manual changes, understand why actual state differs from declared configuration, and decide how to bring both states back to a single source of truth.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, the target environment is where artifacts and configuration are applied to serve an application. Controlling drift ensures environments remain predictable, auditable, and recoverable when needed.

### 1. Desired State vs. Actual State

To detect drift, distinguish two states:

- **Desired state:** the state described in an authoritative configuration source, such as Terraform, Kubernetes manifests, cloud templates, configuration files, or configuration management systems.
- **Actual state:** the resources and settings currently existing in the target environment, observed via APIs, control planes, agents, or inspection tools.

When both states match on managed attributes, the environment conforms to declared configuration. When unexplained or unapproved differences exist, the environment has drift.

For example, configuration declares a service with two instances and allows inbound HTTPS only from the load balancer. An operator might scale instances to four during an incident and open an admin port from a broad IP range. The actual state then differs from declared configuration in both instance count and network rules.

~~~text
Authoritative configuration source
        |
        v
 Desired state -------------------+
                                  | Compare
 Actual state  -------------------+
        ^
        |
 Running resources in the environment
        |
 Changes via console / CLI / API / controller
~~~

Not every difference is drift that requires fixing. Some attributes are platform-generated or continuously changing, such as timestamps, dynamic IP addresses, autoscaled replica counts, or runtime status. Comparison tools must ignore or normalize fields outside the ownership of declared configuration. Meaningful drift is a discrepancy in attributes for which the team has defined an owner and management rules.

### 2. How Manual Changes and Configuration Drift Differ

**Manual change** describes how a change is made: humans or out-of-band processes directly modify running resources outside the pipeline. **Configuration drift** describes the outcome: actual state differs from desired state. A manual change can create drift, yet not every manual change creates drift. If an operator updates source configuration immediately after resolving an incident and the management workflow records the change, state can return to sync.

Conversely, drift can also emerge without an explicit manual action:

- A controller or autoscaler adjusts replicas based on load.
- A cloud provider updates default attributes or resource states.
- A stale pipeline deploys configuration differing from the current Git version.
- An automated script runs outside the configuration management workflow.
- A change in a dependent service produces new values or states.

| Concept | Meaning | Example |
|---|---|---|
| Manual change | Human modifies resources outside the standard config workflow | Opening a firewall port via the cloud console |
| Configuration drift | Actual state differs from declared state | Firewall has an open port disallowed by the manifest |
| Intentional change | Difference reviewed, recorded, and updated in the authoritative source | Adding a firewall rule to IaC code after approval |
| Controller-driven change | Controller alters state according to automated policy | Autoscaler increases replica count under load |

This distinction aids accurate root-cause investigation. If a controller is designed to adjust replicas, actual state changing with load may be intended behavior. If an operator edited firewall rules without updating source code, that is likely drift needing resolution.

### 3. Common Causes of Drift

Drift typically arises when multiple paths can modify a resource or when configuration sources are not updated following an intentional change.

**Emergency hotfixes during incidents.** On-call engineers scale resources, adjust timeouts, open network rules, or toggle features to restore service. Without a post-incident step to record changes, hotfixes persist outside configuration.

**Direct experimentation in shared environments.** Engineers alter environment variables, IAM permissions, or load balancer settings to test hypotheses and forget to revert them.

**Multiple sources managing the same resource.** Part of a resource is managed by Terraform, while another part is edited via console or a separate automation tool. Systems can overwrite each other or remain unaware of the other's edits.

**Pipelines deploying stale configuration.** An old branch or un-updated pipeline reapplies an outdated manifest, pulling actual state away from canonical configuration.

**Divergence between environments.** Staging is modified for testing while production receives changes differently. After many releases, the two environments no longer share a baseline.

**Platform default changes.** Service versions, APIs, or provider modules alter how default values are interpreted. If configuration does not explicitly declare critical attributes, actual state may shift after a refresh or update.

**Overly broad access permissions.** Many people or automations hold direct write permissions to production. It becomes hard to tell who changed what, blurring boundaries between emergency and routine changes.

### 4. Types of Drift to Detect

Drift can appear across multiple layers of an environment:

| Layer | Examples of Discrepancy | Potential Impact |
|---|---|---|
| Compute and scaling | Instance counts, CPU, or memory limits differ from declaration | Insufficient capacity, higher cost, or instability |
| Networking | Firewalls, security groups, routes, DNS, or load balancers differ from config | Connectivity loss, exposed endpoints, or misrouted traffic |
| Identity and permissions | IAM roles, service accounts, or access permissions broadened | Increased risk of unauthorized access |
| Runtime and platform | Runtime versions, extensions, or base images differ from baseline | Inconsistent application behavior |
| Application configuration | Timeouts, feature flags, endpoints, or env vars modified | Functional bugs or cross-environment discrepancies |
| Storage and data | Capacity, mounts, retention, or backup policies differ from declaration | Data loss, disk exhaustion, or failed recovery |
| Workload orchestration | Replicas, resource requests/limits, probes, or policies differ from manifest | Abnormal rollouts or missing application monitoring |
| Security | TLS policies, secret references, or audit settings altered | Data exposure or reduced forensic capability |

Not all discrepancies share equal severity. Changing a descriptive label carries low risk; widening IAM permissions or opening an admin port to the Internet creates immediate high risk. Detection workflows should categorize by impact, sensitivity, and disruption potential.

### 5. Detecting Drift by Comparing State

Detecting drift requires a clear desired-state source and a way to observe actual state. IaC, GitOps, configuration management, and cloud inventory tools typically provide parts of this capability.

**With Infrastructure as Code (IaC).** Tools read current state from providers and compare it against declared configuration to produce a change plan. A plan shows which resources will be created, updated, replaced, or deleted if applied. Output must be reviewed before execution.

For example, with Terraform, `terraform plan` typically refreshes resource info from providers and displays differences against configuration and state. `terraform plan -refresh-only` inspects how out-of-band changes can be updated into state without proposing resource edits from configuration. This is an inspection/planning step; never auto-apply an unreviewed plan.

**With Kubernetes and GitOps.** Controllers compare manifests in Git against objects running in the cluster. Tools detect direct modifications made via `kubectl edit`, `kubectl patch`, or API calls. When Git is authoritative, controllers can flag out-of-sync status or reconcile objects back to declared manifests. Clearly understand which fields are owned by other controllers—such as replicas managed by an HPA—to prevent two controllers from fighting over ownership.

**With cloud configuration and inventory.** Config management services snapshot resources, compare against baselines, or evaluate rules. Provider API audit events help identify the principal, timestamp, and operation that altered a resource.

**With host configuration.** Configuration management tools inspect packages, services, files, permissions, and runtime versions on machines against described state. Results report which hosts drifted, which attributes differ, and remediation priority.

A useful drift report should identify:

- Affected resources and environment.
- Desired attributes and actual values (masking or redacting sensitive data).
- Detection timestamp and when state was last verified.
- Data sources and comparison confidence.
- Risk severity, owner, and recommended action.
- Handling status: newly detected, under investigation, temporarily excepted, or remediated.

### 6. Correlating Audit Logs to Find Manual Changes

Comparing desired state and actual state reveals **what differs**. Audit logs help answer **who did what, when, and through which channel**.

Common log sources:

- Cloud provider API audit logs recording resource create, update, or delete actions.
- Cloud console or control plane activity histories.
- Kubernetes audit logs for API server requests, including principal and verb when enabled.
- Pipeline histories, automation jobs, and commits in configuration repositories.
- Logs from configuration management systems or orchestration tools.
- Change management systems and incident records.

During investigation, correlate when drift appeared with audit events, deployment histories, and repository commits. An API call may come from a user, service account, or automation; inspect both principal and caller source to identify the true actor.

Audit logs must be protected against unauthorized editing or deletion, time-synchronized, and retained long enough for investigations. Storing logs solely on the affected host or cluster allows an attacker to erase traces alongside resources. Forward critical logs to a centralized system with separated access controls.

Not every audit log captures every change. Some changes made by internal systems or providers appear only in separate service events. Therefore, combine multiple sources rather than relying on a single log.

### 7. Safe Drift Resolution Workflow

When drift is detected, do not immediately apply configuration to overwrite actual state. A manual change may be an active hotfix keeping the service up; blindly reverting it could worsen an outage. Follow an ordered workflow:

1. **Confirm detection:** re-run the comparison or check data sources to rule out transient differences, stale data, and dynamic fields.
2. **Assess impact:** identify affected resources, applications, environments, risk severity, and potential disruption if reverted.
3. **Find root cause and actor:** correlate audit logs, pipeline history, commits, tickets, and incident discussions to understand why state changed.
4. **Determine the right state:** decide whether current actual state is wrong or declared configuration is outdated. Check security, capacity, and dependency requirements before concluding.
5. **Choose sync strategy:** revert actual state, update desired state, import resources into management tooling, or record a time-bounded exception.
6. **Review the plan:** inspect diffs/plans, check resources slated for modification or deletion, assess impact, and obtain policy-required approvals.
7. **Apply changes under control:** execute via standard pipelines or tooling, monitor health, and maintain rollback capability.
8. **Verify and record:** re-run drift detection, verify application health, and update change records.

~~~mermaid
flowchart TD
    A["Detect discrepancy"] --> B["Verify desired state and actual state"]
    B --> C["Assess risk and impact"]
    C --> D["Correlate audit logs and change history"]
    D --> E{"Which state is right?"}
    E -->|Actual state wrong| F["Plan reversion"]
    E -->|Declared config outdated| G["Review and update config source"]
    E -->|Unclear / exception| H["Keep state, bound risk, and investigate"]
    F --> I["Review diff/plan and approve"]
    G --> I
    H --> D
    I --> J["Apply via controlled workflow"]
    J --> K["Verify app and run drift detection"]
    K --> L["Record outcome, close or track exception"]
~~~

### 8. Ways to Bring Actual State and Desired State Back into Sync

Once root cause is understood, there are four primary paths:

**Revert actual state to canonical configuration.** Used when a manual change is unacceptable or introduces risk. For instance, remove a temporarily opened firewall rule and restore the reviewed policy. Before reverting, verify the rule is no longer a dependency for running services.

**Update desired state to retain an intentional change.** Used when the live change is necessary and approved. Teams must edit IaC code, manifests, or source configuration, review, test, and deploy through the pipeline so the source of truth reflects the new state.

**Import or adopt resources into management tooling.** Used when resources were created out-of-band yet belong under IaC or config management. Write matching configuration, import the resource into state following tool instructions, and run a plan to confirm the tool does not propose unintended replacements or deletions.

**Record a time-bounded exception.** A discrepancy may need to remain temporarily while awaiting a maintenance window or external dependency. Exceptions require justification, owner, risk, mitigations, expiration date, and closure conditions. Never leave exceptions open indefinitely without an accountable owner.

Immediate restoration is not always possible. Changes involving data, access permissions, or stateful resources require dedicated plans to prevent data loss or service disruption.

### 9. Preventing Drift Through Process and Access Controls

Detecting drift is necessary, yet reducing out-of-band change paths keeps environments far more stable.

- **Pick one authoritative source per resource.** Define which resources are owned by Terraform, GitOps, config management, or a controller. Avoid letting multiple systems write the same attribute.
- **Manage changes via review.** Production configuration changes need diffs, reviewers, checks, and commit history.
- **Restrict direct edit permissions.** Regular users should have read or observer access; production change rights are granted by role and duty.
- **Use controlled break-glass access.** When incidents require emergency changes, use dedicated identities, time-bounded privileges, strong authentication, audit logging, and notifications to accountable owners.
- **Fold emergency changes back into the canonical source.** Once service stabilizes, create commits or change records reflecting hotfixes, review them, and redeploy via standard process.
- **Separate read and write permissions.** Drift detection tools should prefer read-only access; remediation tools need dedicated identities, narrow scopes, and explicit approval conditions.
- **Schedule periodic checks.** Run checks on critical changes, before releases, after incidents, and at cadences matching risk levels.
- **Standardize environment configuration.** Share modules or templates across environments, varying only permitted parameters such as sizing, endpoints, or intentional policies.
- **Document ownership.** Every critical resource needs an accountable team and contact path when drift is detected.

Restricting console access does not mean eliminating emergency operational capabilities. Break-glass privileges are necessary in certain situations, provided they are time-bounded, audited, and followed by post-incident config synchronization.

### 10. Distinguishing Drift from Self-Adjusting System Changes

Some systems continuously tune actual state based on load or operational status. Without clear attribute ownership, drift reports generate false alarms or cause controllers to fight each other.

For example, Kubernetes Horizontal Pod Autoscaler (HPA) adjusts replica counts from metrics. If a Git manifest hardcodes `replicas: 3` while another controller sets replicas to 6, both sources may continuously overwrite one another. In such cases, HPA should own the replica count attribute; declarative configuration must be designed not to contend with that controller.

Similarly, cloud providers may auto-assign IP addresses, timestamps, or identifiers. If declarative configuration does not intend to control these values, do not treat every discrepancy as an error requiring remediation.

To reduce false alerts:

- Define clear ownership per attribute, especially for autoscalers and controllers.
- Ignore runtime- or provider-generated fields when they are not managed configuration.
- Normalize ordering, formatting, and default values before comparing.
- Distinguish expected policy-driven changes from unexplained modifications.
- Never let a reconciliation tool overwrite state actively managed by another controller.

### 11. Example: Detecting a Manually Opened Firewall Rule

Suppose `orders-api` production is managed via IaC. Canonical configuration permits HTTPS only from the load balancer to the application subnet. During a troubleshooting session, an engineer directly adds a rule allowing admin port access from a wide IP range for testing.

After the incident ends, the rule remains in the cloud firewall. The next drift detection run shows actual state contains an extra rule absent from declared configuration.

Resolution workflow:

1. Verify the live rule, source IP range, port, and creation timestamp.
2. Inspect audit logs to identify the principal that created the rule and cross-check the incident ticket.
3. Confirm the application no longer needs the rule and assess unauthorized access risk.
4. Generate a plan removing only the out-of-band rule, inspecting the diff to ensure valid rules remain untouched.
5. Review and apply the plan via the standard pipeline or operational procedure.
6. Re-run drift detection, verify HTTPS traffic from the load balancer, and confirm the admin port is no longer unintentionally exposed.
7. Update the incident record, capture lessons learned, and refine break-glass procedures if needed.

If the rule had been opened intentionally and needed retention, the team would update the policy in source configuration after review. Leaving a rule solely in actual state risks subsequent deployments or reconciliations silently deleting it without warning.

### 12. Integrating Drift Detection into the Deployment Lifecycle

Drift detection should occur at high-value points in the deployment lifecycle:

| Timing | Objective | Appropriate Action |
|---|---|---|
| Before generating a deployment plan | Know whether the current environment deviates from baseline | Run read-only plan or diff; investigate impactful discrepancies |
| Before a production release | Avoid deploying onto an environment in an unknown state | Verify critical drift is resolved or covered by an accepted exception |
| After emergency changes | Ensure hotfixes are captured | Cross-check audit logs, update source config, and re-verify |
| After applying configuration | Confirm state reached desired state | Run diff/readback and verify application health |
| Periodically | Catch out-of-band changes between releases | Run scheduled inventory or drift scans; alert by severity |

Automated remediation does not need to run on every discrepancy. For critical production resources, detect-and-plan-first modes are usually safer. Automated reconciliation fits best when ownership is clear, changes are predictable, safeguards exist, and impact has been evaluated.

### 13. Common Misconceptions

**Assuming every difference between config and reality is an error.** Some values are adjusted automatically by autoscalers or platforms. Identify which attributes are managed and who owns them before fixing.

**Assuming simply running apply eliminates drift.** Applying can alter or delete resources, wiping out a needed hotfix or causing an outage. Understand the diff/plan, check impact, and confirm the right state before applying.

**Assuming manual changes are always wrong.** During incidents, emergency actions may be necessary to restore service. The problem lies in lacking controls, failing to record actions, or failing to sync configuration afterward.

**Assuming audit logs alone suffice to detect drift.** Audit logs show recorded operations, yet may not reflect full current state or internal provider changes. Compare desired state against actual state, using logs to investigate root causes.

**Assuming one passing check guarantees environments stay synced.** Drift can appear immediately after a scan. Combine event-driven, pre-release, and periodic checks.

**Assuming all environments must be identical.** Development, staging, and production may require different sizes, endpoints, or permissions. What must remain consistent is that differences are declared, justified, and controlled.

### 14. Drift Management Checklist

When operating target environments, teams should confirm:

- [ ] An authoritative configuration source exists for every critical resource.
- [ ] Managed attributes are distinguished from attributes auto-adjusted by controllers or providers.
- [ ] Desired state and actual state can be read and compared with appropriate tooling.
- [ ] Drift reports clearly identify resource, attribute, environment, risk severity, and detection time.
- [ ] Audit logs are enabled, centrally stored, and protected against unauthorized modification/deletion.
- [ ] Direct production edit rights are restricted; break-glass actions are time-bounded and logged.
- [ ] Every drift item has an owner, root cause, and resolution path.
- [ ] Plans to revert or update configuration are reviewed prior to application.
- [ ] Emergency changes are folded back into source configuration once incidents stabilize.
- [ ] Exceptions have justification, mitigations, owner, and expiration date.
- [ ] Drift is checked before releases, after critical changes, and periodically.
- [ ] Post-remediation, re-run checks and verify application health.

### Conclusion

Configuration drift occurs when an environment's actual state diverges from its authoritative configuration. Manual changes are a common cause, yet controllers, stale pipelines, and platform updates can also introduce discrepancies. To manage drift effectively, teams must define desired state, observe actual state, combine drift detection with audit logs, and handle each discrepancy based on root cause. Reverting, updating configuration, importing resources, or tracking exceptions all require review and post-apply verification. When all production changes are recorded and reconciled into canonical configuration, environments become easier to reproduce, audit, and deploy safely.
