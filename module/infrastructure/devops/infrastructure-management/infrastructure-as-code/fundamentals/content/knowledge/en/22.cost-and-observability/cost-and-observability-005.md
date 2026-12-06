# Tracking Execution Logs, API Events, and Configuration Changes

When infrastructure is managed with Infrastructure as Code (IaC), a single `terraform apply` is only part of the operational story. Teams also need to know who triggered the change, which pipeline executed it, which APIs the provider called, what responses the platform returned, and how the actual resource configuration changed. Saving only the final "Apply complete" line makes it very difficult to investigate unexpected resource changes, mid-run API failures, or state diverging from live infrastructure.

Tracking execution logs, API events, and configuration change history builds an end-to-end audit trail from commit to running resources. These data sources support incident investigation, auditing, drift detection, and accountability. Within the **DEVOPS_IAC_FUNDAMENTALS** module, they complement the desired state model, dependency graph, and Terraform state with evidence of what actually happened.

## Three Types of Evidence to Distinguish

Three data types are commonly used together, yet answer different questions:

| Data Type | What Does It Reveal? | Examples |
| --- | --- | --- |
| IaC execution logs | Which commands the tool and pipeline ran, in what version and context, and with what outcome? | CI job log, Terraform output, provider debug log |
| API/audit events | Which identity called which API, when, on which resource, and with what result? | AWS CloudTrail, Azure Activity Log, Google Cloud Audit Logs |
| Configuration change history | Which resource attributes changed from what value to what value, when, and across which versions? | AWS Config history, Azure Change Analysis, inventory/configuration history |

For example, a pipeline log may show commit `a1b2c3` ran Terraform on production. An audit event may show the pipeline role called the API to update a security group. Configuration history may show an ingress rule changed from an internal CIDR to a broader range. Combining these sources lets the team pinpoint which pipeline initiated the change and its actual impact.

No single source answers every question on its own. Terraform plans describe intended changes; audit logs record API activity; configuration history reflects resource states or diffs tracked by the service. Link them using identifiers, timestamps, and deployment context.

## IaC Execution Logs

### CI/CD Logs

CI/CD is a critical source for tracing where a change originated. Every run should record at minimum:

- Repository, branch, commit SHA, and associated pull request.
- Run ID, job ID, workflow, and working directory.
- Initiator or triggering event identity.
- Environment, account/project, region, workspace, and backend/state key.
- Terraform, provider, and module versions.
- Commands executed, start/end timestamps, and exit codes.
- Plan artifact, policy report, approval, and apply result.
- Post-deployment test results and links to dashboards/incidents if applicable.

This metadata answers: which run generated the plan, who approved it, which artifact was applied, and which step failed? If logs contain only command output without commit or environment context, tracing changes back to source code becomes unreliable.

### Terraform Output and Log Verbosity Levels

Terraform displays actions and results in the terminal. For deep troubleshooting, diagnostic logging can be enabled via the `TF_LOG` environment variable and written to a file using `TF_LOG_PATH`:

```bash
export TF_LOG=INFO
export TF_LOG_PATH=terraform-debug.log

terraform plan
```

Terraform supports log levels such as `TRACE`, `DEBUG`, `INFO`, `WARN`, and `ERROR` depending on tool/version. More verbose logs help diagnose provider, plugin, or API communication errors. However, debug/trace logs may contain configuration values, request metadata, or sensitive data. Enable them only when needed, restrict read access, protect artifacts, and disable them after investigation.

Never commit `terraform-debug.log`, state, or plans to public repositories. Before sharing logs with support teams, inspect and scrub credentials, tokens, secrets, internal addresses, or sensitive data per policy.

### Recording Step-by-Step Outcomes

Useful operational logs contain more than just "success" or "failed". For every critical step, record:

| Field | Example |
| --- | --- |
| `run_id` | `iac-prod-20261202-0042` |
| `commit_sha` | `a1b2c3...` |
| `environment` | `production` |
| `workspace` | `production-network` |
| `operation` | `terraform-apply` |
| `resource_address` | `aws_security_group.api` |
| `started_at` / `finished_at` | Timestamp with timezone or UTC |
| `result` | `success`, `failed`, `cancelled` |
| `exit_code` | `0`, `1`, or command-specific convention |
| `artifact_id` | Saved plan/report identifier |

These are recommended metadata fields, not a mandatory Terraform schema. Store them in CI job summaries, structured logs, or release management systems. Never place secret values in these fields.

## API Events and Audit Logs

### Why Record API Activity?

IaC providers call platform APIs to read, create, update, or delete resources. Audit logs help determine:

- Which principal or service identity performed the action.
- Which API action/method was invoked.
- Which resource or scope was affected.
- Timestamp, source IP, or user agent if provided by the platform.
- Request ID, operation ID, or correlation ID.
- Outcome: success, denied, timeout, or error.
- Certain request/response parameters logged per platform policy.

Audit logs are especially valuable for distinguishing changes made by a Terraform pipeline from console actions, manual scripts, or another automated service. However, not every API call is logged at the same granularity; enable the right event types and platform logging scopes.

### AWS CloudTrail

AWS CloudTrail records API activity within an AWS account. Key event categories:

- **Management events:** control-plane operations such as creating, modifying, or deleting administrative resources.
- **Data events:** data-plane operations on supported resources, such as S3 object access or certain service invocations. Data events require explicit scope configuration and may incur charges.
- **Insights events:** detect unusual API activity patterns based on service conditions and configuration.

For example, the `AuthorizeSecurityGroupIngress` event helps investigate ingress rule changes. Cross-reference it with principal, request parameters, event time, and API outcome. CloudTrail Event History supports querying management events over the retention window provided by the service; for long-term retention and querying, organizations typically configure a trail or event data store.

Do not assume CloudTrail automatically logs all data operations across all services. Identify required resource types, enable data events where needed, and verify log cost/volume before broad rollout.

### Azure Activity Log and Resource Logs

Azure Activity Log records subscription management-layer events, such as resource creation, updates, deletions, role assignment changes, and select service events. Use Activity Log to identify caller, operation, resource ID, timestamp, and status.

Activity Log differs from resource logs/diagnostic logs. Resource logs record detailed internal service or data-plane activity when supported by the service type and when diagnostic settings are configured to route logs to an appropriate destination. For instance, investigating data access or internal service activity typically requires more than Activity Log alone.

### Google Cloud Audit Logs

Google Cloud Audit Logs include main log groups:

- **Admin Activity:** operations modifying administrative configuration or metadata; many types are logged automatically.
- **Data Access:** data read/write operations; evaluate enablement settings, access permissions, and storage costs.
- **System Event:** actions performed by Google Cloud systems on resources.
- **Policy Denied:** requests rejected due to policy or permission violations.

During investigation, check service, method, principal, resource name, timestamp, status, and related metadata. Access to Data Access logs may be restricted; grant operations teams least-privilege permissions.

### Quick Platform Comparison

| Platform | Audit/Control-Plane | Service or Configuration Data |
| --- | --- | --- |
| AWS | CloudTrail management events | CloudTrail data events, AWS Config history, CloudWatch/service logs |
| Azure | Azure Activity Log | Diagnostic/resource logs, Change Analysis, Azure Monitor |
| Google Cloud | Cloud Audit Logs Admin Activity/System Event/Policy Denied | Data Access logs, Cloud Logging, Cloud Asset Inventory |

Service names and log types vary by platform and resource type. Before relying on a source for compliance or audits, verify which events are recorded by default, which require explicit enablement, retention periods, and supported resource scopes.

## Configuration Change History and Drift Detection

Audit logs show that an action occurred; configuration history reveals which attributes or states changed. The two data types complement each other.

For example, an audit event may record a principal calling an API to update a security group, while configuration history shows exactly which rule was added or removed. An inventory tool can compare configuration snapshots over time to detect differences.

Example services:

- **AWS Config:** records supported resource configurations, stores configuration items, and evaluates compliance using Config Rules. Supported resource types and granularity depend on the recorder, region, and account configuration.
- **Azure Change Analysis:** provides visibility into property changes on supported resources, aiding change tracking across Azure Resource Manager and integrated services.
- **Google Cloud Asset Inventory:** provides asset inventory and change history according to service capabilities, scope, and retention; pair with audit logs to investigate actors and API methods.

### Comparing Desired State, State, and Reality

In Terraform, distinguish three perspectives:

1. **Configuration:** desired state declared in code.
2. **Terraform state:** bindings and attributes stored by Terraform to manage resources.
3. **Remote reality:** actual resource state read by the provider/API from the platform.

A plan can detect drift within the scope readable by the provider by comparing state against remote reality, then comparing the result against configuration. Audit logs and configuration history add context: who made the change, when it happened, and which values changed.

Not every change is unintended drift. A change may have been approved but not yet backported to code, or a dedicated controller may own specific attributes. Identify configuration ownership before remediation.

## Linking Sources Through Correlation

To connect CI runs with API events and configuration changes, use shared identifiers where supported by the platform:

- Commit SHA and pull request ID.
- CI run ID, workflow/job ID.
- Environment, account/project, region, and workspace/state key.
- Pipeline principal/role/session name.
- Terraform resource address and remote resource ID.
- API request ID or operation ID.
- Timestamps in UTC or with explicit timezone offsets.
- Plan artifact digest and policy report ID.

For example, a pipeline can use a role session name containing the run ID, or attach a deployment/run ID tag to resources if permitted by platform and convention. When audit events record the principal/session name and resource ID, investigators can trace back to the exact CI run.

Not every provider supports passing custom correlation IDs into API requests. Without a shared ID, correlate using a combination of timestamps, principal, resource ID, request ID, and CI metadata. Ensure runner and logging clocks are synchronized; clock skew makes event correlation difficult.

## Example: Investigating an Unplanned Security Group Change

Suppose a production application suddenly loses access to an internal API. The Terraform repository has no recent commits around the incident time, and the latest apply succeeded.

An investigation workflow:

1. **Identify the affected resource:** retrieve the security group ID, VPC, region, and consuming workloads.
2. **Check configuration history:** inspect which ingress/egress rules changed, before/after values, and change timestamp.
3. **Query audit events:** find the API action updating the security group, principal, source IP, request ID, and outcome.
4. **Cross-reference CI/CD:** search for matching run IDs, commit SHAs, workflows, and pipeline role identities.
5. **Inspect Terraform state/plan:** check whether code and state are aware of the change; generate a new plan under safe conditions.
6. **Confirm owner and intent:** contact the owning team in case an emergency action or another tool made the change.
7. **Controlled restoration:** if unauthorized, review the plan and apply the standard configuration or follow the incident runbook.
8. **Post-remediation verification:** check connectivity, logs, metrics, and policy status.

Combining the three sources might yield:

| Source | Finding |
| --- | --- |
| CI/CD log | No pipeline apply at incident time; latest run belonged to an older commit |
| Audit log | A user principal called the security group update API at 10:42 UTC |
| Configuration history | Rule allowing internal source traffic was deleted at the same time |
| New Terraform plan | Terraform proposes restoring the rule per Git configuration |
| Integration test | Workload connectivity failed before remediation and succeeded afterward |

This evidence isolates the out-of-band change and verifies remediation. If audit events lack detail or configuration history was not enabled prior to the incident, complete historical reconstruction may be impossible. Logging must be designed before incidents occur.

## Organizing Structured, Queryable Logs

Structured logs enable systems to search, filter, and aggregate rather than parsing free-form text. An illustrative record:

```json
{
  "timestamp": "2026-12-02T10:42:15Z",
  "event_type": "iac_apply",
  "run_id": "iac-prod-0042",
  "commit_sha": "a1b2c3d4",
  "environment": "production",
  "principal": "role/iac-deployer",
  "resource_address": "aws_security_group.api",
  "resource_id": "sg-0123456789abcdef0",
  "operation": "update",
  "result": "success",
  "api_request_id": "example-request-id"
}
```

This is an illustrative organization-defined schema, not a default Terraform or CloudTrail output. In production, `principal`, `resource_id`, and request IDs must come from actual sources; never fabricate placeholder values. Avoid logging request bodies or responses containing secrets.

Design principles:

- Use timezone-aware timestamps, preferably normalized to UTC.
- Use consistent field names across pipelines and environments.
- Distinguish event time, ingestion time, and operation completion time if provided by the source.
- Clarify whether the actor is a user, workload identity, or service principal.
- Normalize resource IDs while retaining raw IDs for API lookups.
- Assign severity and outcome per unified conventions.
- Use correlation IDs to link events belonging to the same deployment.
- Separate technical logs, audit logs, and metrics; do not substitute one for another.

## Storing, Accessing, and Protecting Logs

Execution and audit logs may reveal architecture, accounts, endpoints, identities, security operations, or sensitive data. Protect them as part of infrastructure governance.

Controls to consider:

- Ship critical logs to a centralized store outside the runner's lifecycle.
- Restrict permissions to delete, edit, or modify logging configurations.
- Separate permissions for log creation, log reading, and retention administration.
- Enable encryption in transit and at rest per organizational policy.
- Apply retention periods matching operational, audit, and regulatory requirements.
- Alert on disabling of trails, recorders, diagnostic settings, or retention changes.
- Protect plans, state, provider debug logs, and artifacts that may contain secrets.
- Audit log query permissions so investigators have sufficient access without over-privileging.
- Store critical audit copies in an account/project or logging system with an independent governance boundary if required by architecture.

Do not retain every log indefinitely. Audit/data event volumes can grow large and generate high storage, query, or transfer costs. Define which sources need long-term retention, which need short-term retention, and how to purge safely upon expiration.

## Event-Based and Configuration-Change Alerting

Operators do not have to wait until opening a dashboard to catch sensitive changes. Configure alerts for notable events:

- Deletion or modification of state backends, trails, audit sinks, or logging configurations.
- Security groups opening new ingress from the Internet.
- Changes to IAM roles or trust policies.
- Public access enabled on databases or storage.
- Production resources deleted or replaced outside change windows.
- Unusual API rejections or rising error rates.
- Unfamiliar principals performing administrative actions.
- Critical resources changing repeatedly within a short period.

Event-driven alerts lower detection latency, while scheduled scans/plans catch drift missed by events. Combining both is generally more effective than relying on one source alone.

### Distinguishing Alerts from Remediation

An alert merely notifies that a condition occurred. Automatically reverting configuration is a separate action requiring careful design. For example, automatically closing every new ingress rule could disrupt an approved emergency fix. Before enabling auto-remediation, evaluate finding confidence, resource scope, owner, exceptions, and rollback.

For changes potentially impacting production, start with alerts and tickets, then have the owner confirm and use IaC to restore standard state via review/approval. Automate fixes only for narrowly scoped, tested behaviors with clear recovery paths.

## Integrating Logs and Audits with CI/CD

A pipeline can produce a traceable chain of events:

```mermaid
flowchart TD
    A[Git commit and pull request] --> B[CI run metadata]
    B --> C[Validate, test, and plan]
    C --> D[Policy report and approval]
    D --> E[Terraform apply]
    E --> F[Provider calls platform APIs]
    F --> G[Cloud audit event]
    E --> H[CI execution log]
    F --> I[Configuration history]
    G --> J[Central log platform]
    H --> J
    I --> J
    J --> K[Correlation and alerts]
    K --> L[Investigation, compliance, and drift response]
```

To make this chain work:

1. CI generates a run ID and records commit/environment metadata.
2. Pipelines use a deployment identity distinguishable in audit logs.
3. Terraform outputs and plan artifacts are stored with access controls.
4. Cloud audit trails are enabled for required event types.
5. Configuration recorders/history are configured for critical resources.
6. Logs are shipped to a central store with normalized fields.
7. Dashboards, queries, and alerts link run ID, principal, resource ID, and timestamp.
8. Incidents/runbooks specify how to look up evidence and who is accountable.

Pipelines must not have permission to delete or alter their own audit logs. If the same identity that deploys can also disable trails or erase logs, the trail can be tampered with by the entity being monitored. Separation of duties and governance boundaries strengthen evidence integrity.

## Operational Dashboards and Queries

An IaC/operations dashboard can answer:

- How many applies occurred by environment and outcome?
- Which resources change frequently or are modified outside the pipeline?
- Which API actions fail or get denied most often?
- Which principals perform production changes?
- Were any changes made outside maintenance windows?
- Were there any gaps where audit/config recorders stopped recording data?
- Which drift findings lack an owner or remain unresolved?
- How are logging, storage, and query costs trending?

Build dashboards from clearly attributed sources. For instance, count successful applies from CI/CD run metadata; count API mutations from audit logs; count drifted resources from configuration compliance. Do not add retry events or read-only API calls to resource mutation counts if the dashboard is meant to track mutations.

## Limits of Logging and Observability

Good logging does not mean complete visibility:

- Some APIs or resource types lack full audit/configuration history.
- Data access events may require explicit enablement and incur extra cost.
- Logs can be delayed, dropped, or incomplete during sink outages.
- A successful API request does not guarantee an asynchronous operation has finished.
- Audit logs record the action, but may omit complete before/after configuration values.
- Configuration history may not pinpoint the exact actor without pairing with audit logs.
- Terraform debug logs may contain sensitive data and should not remain enabled continuously at TRACE level.
- Absence of events does not prove no change occurred if logging was disabled or coverage was incomplete.
- Unsynchronized clocks complicate timestamp correlation across CI, cloud, and log platforms.

Therefore, monitor the logging system itself: delivery heartbeats/health, trail/recorder status, ingestion delay, retention, and alerts when data sources go silent. The audit monitoring system must itself be monitored.

## Checklist for Implementing Monitoring on an IaC Module

| Item | Question to Confirm |
| --- | --- |
| CI metadata | Are commit, run ID, actor, environment, and workspace captured? |
| Terraform logs | Is required output saved and debug logging enabled only with justification? |
| Plan artifacts | Are saved plans/JSON protected and tied to approvals? |
| Cloud audits | Are required management/data events enabled? |
| Configuration history | Are critical resources tracked by recorders/history? |
| Identity | Are pipeline roles/sessions and human operators distinguishable? |
| Correlation | Can CI runs be linked to API requests and resource IDs? |
| Central storage | Are logs shipped centrally with retention and access controls? |
| Alerting | Are alerts configured for disabled logging or sensitive mutations? |
| Cost | Have event volume, storage, and query costs been estimated? |
| Incident response | Do runbooks guide evidence lookup and preservation? |
| Privacy/secrets | Do logs avoid leaking tokens, secrets, and sensitive data? |

## Example: Tracking Changes to an IAM Role

A Terraform pipeline modifies the trust policy of an IAM role used by a production workload. The team wants to verify the change was executed properly and remains traceable.

Before applying, the PR records the commit SHA, plan artifact, and policy results. Reviewers verify which principals are allowed to assume the role and the scope of the trust relationship. During apply, CI uses a deployment role with a session name containing the run ID if supported by the identity mechanism. CloudTrail logs API mutations on the IAM role. Configuration history or IAM API queries confirm the active trust policy. The central logging platform links events by principal, request ID, resource ARN, and CI run.

Post-deployment, the team runs positive tests confirming valid workloads can assume the role and negative tests confirming out-of-scope identities are denied. If audit logs reveal another principal modified the trust policy outside the corresponding run, an alert opens an incident for the owner to investigate. To restore, the team updates IaC and uses plan/approval to return the configuration to desired state.

The evidence chain comprises:

1. PR/commit showing intended change.
2. Saved plan showing Terraform planned to update the trust policy.
3. Approval record confirming review by accountable personnel.
4. CI log confirming run and execution identity.
5. Audit event confirming API mutation and actor.
6. API/configuration inspection confirming post-change trust policy.
7. Positive/negative access tests confirming permission behavior.

No single item replaces the entire chain. Combining them provides robust evidence for investigation and auditing.

## Common Mistakes

- **Saving only Terraform's final output.** Lacking run ID, commit, actor, and per-step execution hinders traceability.
- **Treating plans as audit logs.** Plans describe intended changes, not proof that APIs were actually called.
- **Equating API success with readiness.** Asynchronous operations require waiting for completion and verifying state.
- **Omitting needed data events.** Management events do not cover all data-access activity.
- **Having audit logs without configuration history.** Shows who called an API, but makes determining exact before/after attributes difficult.
- **Failing to link CI runs with principals.** Makes distinguishing pipeline changes from manual actions difficult.
- **Leaving TRACE enabled continuously.** Increases log volume and exposure risk for sensitive data.
- **Granting pipelines permission to delete audit trails.** Compromises the trustworthiness of evidence being monitored.
- **Ignoring log delivery health.** Log stores can silently drop data unnoticed.
- **Retaining logs indefinitely without cost analysis.** Event volume, storage, and queries can escalate rapidly.
- **Auto-remediating every finding.** May overwrite emergency changes or disrupt production.

## Self-Check Exercise

A production security group has new ingress opened from the Internet. The Terraform repository has no corresponding commit, and the latest pipeline succeeded the previous day.

Determine:

1. Which log source should be queried to see which principal called the API to update the security group?
2. Which data shows the rules before and after the change?
3. How can you link the audit event to a CI run or confirm it was an out-of-band manual action?
4. If audit logs lack the needed data event, does that prove no action took place?
5. How should Terraform state and a new plan be checked prior to remediation?
6. Which artifacts require protection because they may contain sensitive data?
7. What alert should fire if the audit trail or configuration recorder stops working?

Hint: check the corresponding CloudTrail management event to identify principal, event time, request ID, and resource ID; use AWS Config history or APIs to inspect before/after rules. Compare principal/session against CI run metadata. If logging scope is not enabled, absence of events does not prove no change occurred. Inspect state and plan before restoring desired state, while protecting plans, state, and logs. Alert whenever trails/recorders or log delivery stop working.

Tracking execution logs, API events, and configuration history connects intent in Git to platform actions and live infrastructure state. With structured logs, clear identities, correlation IDs, proper retention, and security controls, teams can investigate unexpected changes, detect drift, and reliably prove IaC change provenance.
