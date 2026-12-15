# Minimize service privilege

> Chapter: Attack surface reduction  
> Topic: Minimize service privilege

## Learning objectives

After this lesson, learners will be able to:

- Explain why overly broad privileges on a service expand the attack surface and blast radius when a service is compromised.
- Build an inventory of service identities, resources, actions, and effective permissions across application, cloud, OS, container, database, and network layers.
- Design permissions following the principle of least privilege, scoped by resource, action, condition, and time.
- Separate identities by workload, environment, and task; eliminate shared credentials and standing administrative privileges.
- Verify effective permissions, detect excessive privileges, and roll out changes in a controlled manner.

## 1. Why minimize service privilege?

A service typically needs to access data, invoke APIs, write logs, read configurations, use cryptographic keys, or interact with other services. Each permission creates an action capability. If the service's identity is stolen, its process is exploited, or its configuration is altered, an attacker can leverage those very legitimate permissions to expand the compromise.

For example, a service that solely generates end-of-day reports runs under a database administrator account. When a SQL injection flaw occurs, an attacker can read data outside the reporting scope, modify records, or create new accounts. The initial vulnerability resides in the application; overly broad privilege turns it into a data and system-integrity incident.

The principle of least privilege requires each service identity to hold only the permissions needed to complete its defined task, on the right resources, within the right context and timeframe. Permissions must be granted intentionally, with an owner, business justification, and verifiability.

Minimizing privilege reduces post-compromise exploitability. It also limits lateral movement, out-of-scope data access, configuration changes, and cascading impact across components. It is an attack surface reduction measure because it narrows the set of actions reachable from a point of entry.

## 2. What layers compose service privilege?

Do not inspect cloud IAM permissions alone. A service can inherit permissions across multiple layers simultaneously; effective privilege is the union of identity, policies, groups, roles, default permissions, runtime settings, and network paths.

| Layer | Example permissions to inspect | Risk when overly broad |
|---|---|---|
| Workload identity | Service accounts, managed identities, workload identities, client credentials | Service impersonation or credential reuse on other workloads |
| Cloud IAM | Read/write objects, manage keys, create VMs, edit policies | Data access or cloud administrative takeover |
| Operating system | UID/GID, sudo, Linux capabilities, file and socket permissions | Secret reading, system modification, or privilege escalation |
| Container/orchestrator | Privileged containers, host namespaces, Kubernetes RBAC | Container escape or cluster control |
| Database | SELECT, INSERT, UPDATE, DELETE, DDL, admin privileges | Reading, modifying, or deleting out-of-scope data |
| Network | Inbound/outbound connections, permission to call internal services | Accessing unrelated services, lateral movement |
| Secrets and keys | Read secrets, decrypt, sign, issue tokens | Stealing credentials or misusing keys |
| Pipeline and deployment | Build, deploy, modify infrastructure, publish artifacts | Turning pipelines into paths to hijack runtime environments |

Distinguish three concepts:

- **Authentication** verifies the calling identity.
- **Authorization** decides what that identity is permitted to do on which resources.
- **Effective permissions** are the actual resulting set of usable permissions after combining policies, groups, roles, bindings, conditions, and runtime configuration.

A seemingly narrow policy can still yield broad access if the identity also belongs to another group, inherits another role, or runs in an environment with high default privileges. Reading policy text alone is therefore necessary but insufficient.

## 3. Inventorying identities and current permissions

Start with a list of active services and the identities each uses. Do not guess from account names; verify through deployment configs, runtime state, IAM systems, auth logs, and service owners.

For each service, gather at minimum:

| Field | Question to answer |
|---|---|
| Service and owner | Which component uses the identity? Who is business and technical owner? |
| Environment | Does the identity belong to dev, test, staging, or production? |
| Principal | Which service account, role, managed identity, or credential is used? |
| Task | Which business operations are actually required? |
| Resources | Which buckets, tables, queues, APIs, secrets, or hosts must the service access? |
| Actions | Does it need read, write, update, delete, list, invoke, or administer? |
| Conditions | Can access be constrained by namespace, tenant, prefix, network, source identity, or time? |
| Usage evidence | Which logs show the permission being used, when, and by which workload? |
| Dependencies | Which components call this service, and which components does it call? |
| Lifecycle | Who approves, when is it reviewed, and how are permissions revoked? |

Evidence sources typically include declarative configs, IAM policies, role bindings, deployment manifests, systemd unit files, database grants, secret managers, audit logs, and runtime telemetry. Record both declared permissions and observed used permissions.

Logs do not prove an unused permission is unneeded. A monthly job or emergency handler may appear rarely. Reconcile logs against business calendars, runbooks, owners, and error-handling flows before revoking.

Do not collect plaintext secrets when building the inventory. Record only the secret identifier, scope, authorized reading principals, purpose, and lifecycle details.

## 4. Process for determining least privilege

### Step 1: Describe tasks in concrete actions

Avoid vague descriptions like "service needs storage access." Specify which objects the service reads, which prefixes it writes to, whether listing is needed, whether deletion is needed, and in which flow operations occur.

Example:

- The reporting service reads aggregated data from table `daily_metrics`.
- The service writes output files to prefix `exports/daily/`.
- The service sends notifications to one specific queue.
- The service does not need to create buckets, edit policies, delete source data, or read another workload's secrets.

An explicit action list turns business requirements into testable policies.

### Step 2: Choose dedicated identities per workload

Each service or workload group sharing a trust boundary should have its own identity. Separate identities between production and non-production, between tenants needing isolation, and between tasks with differing risk profiles.

Do not share one service account across multiple applications merely for convenience. If one workload is compromised, shared credentials complicate attribution and revocation while expanding blast radius to remaining workloads.

### Step 3: Narrow resources

Prefer binding permissions to specific ARNs, resource IDs, table names, queues, namespaces, schemas, or paths. Where the platform supports conditions by tag, tenant, prefix, or project, apply them as additional constraints.

Account-wide, project-wide, all-bucket, or all-namespace permissions should exist only with documented technical justification and compensating controls.

### Step 4: Narrow actions

Grant strictly the operations the service requires. For instance, a report reader usually needs `GetObject`, not `PutObject`, `DeleteObject`, or bucket administration. A message producer may need send access on one queue, not read or delete access across all queues.

Avoid action wildcards like `*` or broad admin roles. If an administrative action is genuinely required, separate it into a distinct workflow with approval and time bounds.

### Step 5: Constrain by context and time

Apply architecturally meaningful conditions: only from an authenticated workload identity, only within a namespace, only via a private endpoint, only for a specific tenant, only through a designated service, or only during a granted window.

Standing privileges should be replaced with short-lived tokens, time-bound assumed roles, or session-based approvals where supported by the platform.

### Step 6: Verify effective permissions and denials

Simulate or test policies after aggregating permissions. Confirm valid operations succeed and out-of-scope operations are denied. Check both direct calls and calls routed through intermediary services.

### Step 7: Roll out, observe, and review

Roll out changes per service or small batch. Monitor authorization errors, latency, queues, scheduled jobs, and audit logs. Once stable, remove old policies and record owner, rationale, and next review date.

## 5. Separating identities by task and environment

A single service can perform multiple functions with distinct privilege needs. Avoid lumping everything under one principal if tasks can be split into separate workloads or roles.

Example for a reporting system:

| Component | Appropriate permissions | Permissions to omit |
|---|---|---|
| Data-reading worker | Read designated summary tables | DDL, DB admin, reading secret tables |
| File-export worker | Write to export prefix | Deleting source objects, editing bucket policies |
| Notification worker | Send to a specific queue | Listing or deleting other queues |
| Deployment job | Deploy application versions via pipeline | Reading production business data |
| Schema-admin job | Run migrations during release windows | Being used as a standing runtime identity |

Task separation minimizes each component's privileges and clarifies incident investigation boundaries. If a workflow spans multiple steps, use dedicated principals or task-scoped tokens per step.

Dev environments must not reuse production credentials. Test data must not automatically inherit access to real production data. Separate identities and resources prevent a test-environment flaw from becoming a path into production.

## 6. Narrowing Cloud IAM permissions

Cloud IAM must constrain principal, action, resource, and condition simultaneously. The example below illustrates a role allowed solely to read objects in a report export prefix and list that exact prefix on a bucket. Account names, buckets, and regions are sample placeholders to replace with actual identifiers.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ReadDailyExports",
      "Effect": "Allow",
      "Action": [
        "s3:GetObject"
      ],
      "Resource": "arn:aws:s3:::reports-prod/exports/daily/*"
    },
    {
      "Sid": "ListDailyExports",
      "Effect": "Allow",
      "Action": [
        "s3:ListBucket"
      ],
      "Resource": "arn:aws:s3:::reports-prod",
      "Condition": {
        "StringLike": {
          "s3:prefix": [
            "exports/daily/*"
          ]
        }
      }
    }
  ]
}
```

When applying similar policies, verify syntax and semantics for your cloud provider, especially conditions, resource-level permissions, and inherited rights. Some actions do not support identical resource granularity; in those cases, split roles, introduce a controlled proxy, or narrow the scope of the service hosting that action.

Practical principles:

- Prefer workload identities or managed identities over long-lived access keys.
- Do not grant IAM administration, credential creation, or trust-policy editing to runtime services unless required by their function.
- Separate permissions for reading data, writing data, encrypting/decrypting, and managing keys.
- Scope permissions to concrete resources and matching conditions.
- Audit inherited permissions from groups, permission sets, organization policies, and role assumptions.
- Use audit logs and permission analyzers to spot unused policies or high-impact rights; verify business needs before removal.

Do not equate a short policy with a safe policy. A single statement allowing `*` can be vastly broader than a longer policy with explicit conditions.

## 7. Restricting OS process privileges

Services should not run as `root` or administrative accounts unless strictly required. Create dedicated UIDs/GIDs, grant read/write access solely to the service's data directories, and restrict execution of privileged commands.

Illustrative systemd configuration example:

```ini
[Service]
User=svc-report
Group=svc-report
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=strict
ProtectHome=yes
ProtectKernelTunables=yes
ProtectKernelModules=yes
ProtectControlGroups=yes
RestrictSUIDSGID=yes
CapabilityBoundingSet=
ReadWritePaths=/var/lib/report
```

Test this configuration against actual paths, libraries, and write needs of the application. `ProtectSystem=strict` mounts the filesystem read-only within systemd's scope; `ReadWritePaths` grants write access to designated directories. `CapabilityBoundingSet=` strips Linux capabilities from the process, so verify the service needs no special capabilities.

Additionally:

- Do not place services in groups able to read config files or secrets of other workloads.
- Avoid unrestricted sudo; if an admin command is needed, pin exact binaries, arguments, and owners.
- Protect socket, PID, log, and temporary files with proper ownership/group permissions.
- Avoid world-readable config files containing credentials.
- Monitor child processes: a low-privilege UID service can still spawn other programs with equivalent privileges.

## 8. Restricting container and Kubernetes privileges

Containers do not automatically establish a complete security boundary. Container privileges depend on the in-container user, Linux capabilities, namespaces, volume mounts, runtime, and node configuration.

Condensed configuration example:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: report-worker
  namespace: reporting
automountServiceAccountToken: false
---
apiVersion: v1
kind: Pod
metadata:
  name: report-worker
  namespace: reporting
spec:
  serviceAccountName: report-worker
  containers:
    - name: worker
      image: example.invalid/report-worker:1.0
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
        seccompProfile:
          type: RuntimeDefault
```

This is an illustrative example; customize images, volume mounts, and parameters per workload. If the application needs temporary file writes, mount a dedicated volume with proper ownership rather than leaving the entire root filesystem writable.

For Kubernetes RBAC:

- Create dedicated ServiceAccounts inside appropriate namespaces.
- Enable automatic token mounting only when the workload needs to call the Kubernetes API.
- When API access is needed, create Roles with minimal verbs and resources; avoid broad ClusterRoleBindings.
- Use `resourceNames` where appropriate to target specific objects.
- Do not grant `create`, `delete`, `patch`, or `update` on secrets, pods, roles, and service accounts unless required.
- Avoid `privileged: true`, `hostNetwork`, `hostPID`, `hostPath`, and added capabilities without risk analysis.
- Inspect node permissions, admission policies, and cloud-linked workload identities.

Example Role permitting read access solely to a specific ConfigMap:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: report-config-reader
  namespace: reporting
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["report-config"]
    verbs: ["get"]
```

Do not grant read access to all secrets just to fetch one configuration. ConfigMaps and Secrets serve distinct purposes; credentials must be delivered via a secret manager or proper mechanism with workload-scoped read permissions.

## 9. Restricting database privileges

Create dedicated database roles per service and grant access solely on required schemas, tables, or views. Avoid using owner, superuser, or migration accounts as runtime accounts.

Example of a reporting service reading only a single view:

```sql
CREATE ROLE report_reader LOGIN;
GRANT CONNECT ON DATABASE analytics TO report_reader;
GRANT USAGE ON SCHEMA reporting TO report_reader;
GRANT SELECT ON TABLE reporting.daily_summary TO report_reader;
```

Adapt this example to your DBMS, authentication setup, and default schema privileges. For PostgreSQL, verify permissions on sequences, functions, schemas, default privileges, and inherited roles.

Key principles:

- Use column- or row-restricted views when a service does not need full tables.
- Separate read, write, and migration roles.
- Grant `INSERT`, `UPDATE`, or `DELETE` only on specific tables if required by business flows.
- Never grant extension, role, database creation, or schema alteration rights to standard runtime accounts.
- Use transactions and query timeouts to contain fault impact.
- Review `PUBLIC` permissions, role memberships, stored procedures, and function execution privileges.
- Log sensitive access per data protection and retention policies.

When a service needs to update specific columns, consider a purpose-built API or stored procedure rather than granting table-wide write permissions.

## 10. Restricting network access paths

IAM permissions do not replace network controls. If a service only needs to reach a database and one internal API, restrict outbound traffic to those destinations and ports. Similarly, open inbound only to identified callers.

Combine layers:

- Network policies or firewalls limiting source, destination, protocol, and port.
- Service meshes or API gateways authenticating workloads and enforcing service-level authorization.
- DNS and service discovery publishing only needed endpoints.
- Avoid allowing every workload in a subnet to call every internal port without justification.
- Log actual network flows to uncover undeclared dependencies.

A network allowlist does not prove business authorization. Workloads inside a trusted network still require authentication and resource authorization at the application layer.

## 11. Managing secrets, tokens, and keys

Credentials are the means of exercising privileges. If a secret carries broad rights, anything able to read it inherits those rights.

Good design requires:

- Issuing separate secrets per service and environment.
- Storing in a secret manager or appropriate identity system; avoid hardcoding in source, images, logs, and public configs.
- Granting secret read access to specific principals.
- Using short-lived tokens and scoped audiences/permissions where supported.
- Rotating credentials based on sensitivity and operational feasibility.
- Immediately revoking credentials when services retire, exposure is suspected, or owners change.
- Separating key usage permissions from key lifecycle administration.
- Never letting a service read an entire secret store just to obtain one secret.

During rotation, support a controlled transition: issue the new credential, update workloads, verify health, then revoke the old credential. Avoid keeping two active credentials indefinitely.

## 12. Restricting CI/CD and operational tooling privileges

Pipelines can deploy code, read artifacts, access registries, and alter infrastructure. If a pipeline shares production administrative rights, a pipeline modification or leaked token can impact the entire environment.

Separate at least these roles where architecture permits:

- Build: read required source, produce artifacts, and push to designated registries.
- Release: verify artifacts and generate release requests.
- Deploy: deploy approved artifacts into the target environment.
- Infrastructure: modify infrastructure resources within module scope.
- Runtime: hold only permissions needed to serve requests and business data.

Use federated identities or short-lived credentials for runners. Scope permissions by repository, branch, environment, and workflow. Protect production secrets behind approval gates and separate access controls.

Never grant a runtime service permissions to edit its own pipeline or release new versions of itself without explicit architectural justification.

## 13. Verifying permissions before and after changes

A privilege change is complete only with evidence that valid operations continue working and out-of-scope actions are denied.

Verify against a test matrix:

| Test group | Example | Expected outcome |
|---|---|---|
| Positive test | Read object in granted prefix | Succeeds |
| Negative test | Read object in another prefix | Denied |
| Negative test | Delete source object | Denied |
| Identity isolation | Use service A's identity to access service B's private resource | Denied |
| Environment isolation | Staging identity accessing production resource | Denied |
| Expiration | Use expired token | Denied |
| Revocation | Use revoked credential | Denied |
| Runtime | Inspect UID, capabilities, and filesystem | Matches approved baseline |
| Audit | Invoke permitted and denied actions | Logs provide full traceability |

Use policy simulators, permission analyzers, RBAC inspection commands, database catalog queries, and platform audit logs. Each tool has limitations; simulation results must be validated by testing in an appropriate environment.

Never test destructive actions in production to prove denial. Use test environments or non-mutating checks, such as verifying authorization prior to execution.

## 14. Rolling out changes safely

Narrowing privileges can break infrequent jobs. Therefore, roll out incrementally with observability and recovery:

1. Document current policies, principals, resources, and owners.
2. Identify valid operations via documentation, logs, job schedules, and owner confirmation.
3. Author a narrower policy; retain the prior config in version control.
4. Run static checks, policy simulations, and positive/negative tests.
5. Deploy to a lower environment or canary workload.
6. Monitor authorization errors, failed jobs, retries, backlogs, and business alerts.
7. Expand in small batches once stability is proven.
8. Revoke old policies, unused credentials, and unowned roles.
9. Update inventories, runbooks, flow diagrams, and the next review date.

If errors arise, pinpoint the exact denied action and resource. Grant only the narrow missing permission for justified operations. Never fix errors by re-attaching broad admin roles, as that masks the root cause and restores all original risk.

## 15. Continuous review and handling privilege exceptions

Service privileges evolve with application versions, data, integrations, and architecture. Tie reviews to the service lifecycle rather than performing them once.

Events that should trigger review:

- Creating a new service or principal.
- Adding new APIs, buckets, databases, queues, or data flows.
- Changing deployment environments, tenants, or trust boundaries.
- Adding write, delete, decrypt, or admin permissions.
- Changing owner, vendor, or authentication model.
- Detecting leaked credentials, anomalous access, or service compromise.
- Retiring or replacing a service.

Exceptions require an approver, rationale, scope, expiration, monitoring measures, and removal plan. Never turn temporary exceptions into permanent policies. Alert prior to expiration and verify revocation.

For emergency access, use break-glass accounts or audited session-based elevation. Record requester, approver, purpose, actions performed, and revocation timestamp. Protect and periodically test emergency accounts.

## 16. Illustrative scenario: narrowing privileges of a report export service

A system runs a daily `report-worker` service. It reads summary data, produces a CSV file, and sends a completion notification. Configuration inspection reveals the workload uses a role allowing reading all buckets, writing any object, deleting objects, reading secrets, and editing certain IAM resources.

**Task analysis**

- Read one summary view.
- Write files to `reports-prod/exports/daily/`.
- Send notifications to queue `report-completed`.
- Read a dedicated database connection secret.
- No need to delete data, manage buckets, read other secrets, or alter IAM.

**Post-reduction design**

- Create a dedicated workload identity for `report-worker`.
- Grant read access solely on the database view.
- Grant write access solely to the report export prefix.
- Grant send permission to one queue.
- Restrict read access to one specific secret.
- Run the container as a non-privileged UID, read-only filesystem, and zero Linux capabilities.
- Restrict outbound traffic to required database, queue endpoint, and secret manager.

**Verification**

| Scenario | Required outcome |
|---|---|
| Generate scheduled report | Succeeds |
| Read designated view | Succeeds |
| Write file to daily prefix | Succeeds |
| Write file to another prefix | Denied |
| Delete source file | Denied |
| Read another service's secret | Denied |
| Modify IAM policy | Denied |
| Call unrelated admin API | Denied |

After testing, operations monitors across representative run cycles, including retries and error handling. Once confirming no reliance on the legacy role, broad permissions are revoked and service records updated.

The key takeaway is translating business requirements into concrete actions, then mapping each action to specific resources and principals. This enables explaining why each permission exists and proving out-of-scope actions are blocked.

## 17. Common design errors

| Error | Consequence | Remedy |
|---|---|---|
| Sharing one service account across apps | Difficult attribution/revocation; wide blast radius | Separate principals per workload and environment |
| Using admin privileges to avoid permission errors | Application bugs escalate to admin compromises | Identify actual actions/resources and grant narrow permissions |
| Checking only declared policies | Misses inherited or default permissions | Inspect effective permissions and role memberships |
| Relying solely on short-term logs | Misses rare periodic tasks | Reconcile against business schedules and owners |
| Granting wildcards for convenience | Increases out-of-scope access | Restrict resources, actions, and conditions |
| Mixing runtime and migration rights | Standing service can alter schemas | Use release-scoped migration principals |
| Shared long-lived credentials | Hard to revoke and easy to reuse | Workload identities, short-lived tokens, dedicated secrets |
| Running only positive tests | Unknown whether out-of-scope actions are blocked | Add negative tests |
| Re-enabling admin rights on error | Restores risk and hides root cause | Add only the specific missing permission with expiry |
| Unowned exceptions | Temporary privileges last forever | Assign owner, expiry, and revocation workflow |

## 18. Tracking metrics

Use metrics to observe trends rather than treating a single number as absolute proof of security.

- Percentage of services with dedicated principals and identified owners.
- Percentage of production services operating without standing administrative privileges.
- Count of policies with wildcard actions or resources and approved exceptions.
- Count of long-lived credentials, shared credentials, and secrets lacking rotation schedules.
- Count of principals holding permissions without usage evidence over the chosen observation window.
- Count of overdue or unowned privilege exceptions.
- Percentage of services with both positive and negative tests for critical privileges.
- Time from service retirement to credential and permission revocation.
- Count of authorization errors following each privilege reduction wave.

Segment by risk tier, data type, and environment. For instance, public-data read rights carry different impact from customer-data decryption or trust-policy modification rights.

## 19. Implementation checklist

### Inventory

- [ ] Service has clear owner and business purpose.
- [ ] Actual service principal is verified.
- [ ] Permissions checked across cloud, OS, container, database, network, and secrets.
- [ ] Inherited and effective permissions inspected.
- [ ] Logs reconciled with job schedules and error-handling flows.

### Design

- [ ] Identities separated by workload and environment.
- [ ] Resources narrowed specifically.
- [ ] Actions include only required operations.
- [ ] Conditions and time bounds applied where appropriate.
- [ ] Runtime holds no redundant admin or OS privileges.
- [ ] Credentials issued separately, protected, and given clear lifecycles.
- [ ] CI/CD permissions separated from runtime permissions.

### Verification and operations

- [ ] Positive tests confirm valid tasks continue working.
- [ ] Negative tests confirm out-of-scope actions are denied.
- [ ] Cross-environment, cross-tenant, and cross-identity isolation verified.
- [ ] Logs trace both permitted and denied operations.
- [ ] Rollout, monitoring, and rollback plans in place.
- [ ] Exceptions have owner, rationale, and expiry date.
- [ ] Legacy permissions and unused credentials are revoked.

## 20. Hands-on exercises

**Exercise 1: Permission mapping**

Select a service in a test environment. List principals, resources, actions, conditions, permission sources, and usage evidence. Flag permissions lacking business justification.

**Exercise 2: Minimal policy design**

For a service reading summary data and writing output files, build a permission matrix across database, object storage, queue, secret manager, and runtime. Tie every permission to a specific business step.

**Exercise 3: Denial testing**

Write at least three negative test cases: accessing another service's resource, executing an ungranted action, and presenting an expired token. Record outcomes, logs, and how to trace the requesting principal.

**Exercise 4: Revocation plan**

Pick an existing broad permission in a test environment. Propose a replacement policy, testing approach, canary phase, rollback criteria, and evidence required to delete the legacy permission.

**Completion criteria**

Learners finish when they can explain a service's mission, pinpoint its principal and effective permissions, propose least-privilege scope, prove valid tasks succeed, prove out-of-scope actions fail, and describe the revocation process.

## Glossary

- **Principal:** Identity evaluated by the system for authorization, such as a user, service account, or workload identity.
- **Workload identity:** Identity bound to a running application or workload, typically authenticated via short-lived credentials or execution-environment attestation.
- **Least privilege:** Principle of granting solely the minimum permissions required to accomplish a task.
- **Effective permissions:** Resulting set of usable permissions after combining policies, roles, groups, bindings, and conditions.
- **RBAC:** Role-Based Access Control.
- **Capability:** Special process privilege in the Linux operating system.
- **Break-glass access:** Controlled emergency access mechanism that is logged and revoked after use.
- **Negative test:** Test confirming an unauthorized action is actually denied.

Minimizing service privilege is an ongoing discipline. Every service requires a clear identity, task-bound permissions, verification evidence, and an accountable reviewer. When maintained alongside development and operational lifecycles, a single entry point is far less likely to become an avenue into unrelated resources.
