# IAM Permissions, Service Accounts, and Data Access Boundaries

Connecting a cloud to Datadog means granting an identity the ability to read selected data sources and delivering that data into an observability organization. A proper configuration must answer who is authenticated, what they can do, on which resources, and who can view the data once collected.

This lesson explains permission layers across AWS, Google Cloud, Azure, and Kubernetes/serverless workloads. The examples are models for reading and designing permissions; no single policy applies verbatim to every account or every Datadog feature. Actual permission lists must be cross-checked against the integration, site, partition, and enabled features.

## 1. Four Distinct Questions About Access

| Question | Configuration Layer | Example |
|---|---|---|
| Who can configure the connection? | Setup user or pipeline permissions | Create roles, edit trust, grant bindings, configure integration |
| Who authenticates to collect data? | Identity and trust/authentication | Datadog assumes a role or impersonates a service account |
| What can that identity read? | Authorization and resource scope | Metrics, metadata, events/logs in specific accounts/projects/subscriptions |
| Who can view/edit data in Datadog? | Datadog access controls | User roles, per-product/resource permissions |

Someone allowed to set up an integration does not mean the runtime collector needs those same administrative privileges. A collector reading cloud metrics does not mean everyone in Datadog should view all collected data.

Model:

```mermaid
flowchart LR
    U[Setup user or pipeline] --> C[Configure trust and permissions]
    C --> I[Collection identity]
    I --> R[In-scope cloud resources]
    R --> D[Datadog organization]
    D --> V[Authorized users and automation]
```

When troubleshooting, identify which edge of the diagram is failing. Fixing a cloud role will not resolve a user lacking permissions to configure integrations in Datadog; granting Datadog Admin will not turn a denied cloud API call into an allowed one.

## 2. Authentication Differs from Authorization

Authentication identifies who the caller is or which identity the caller may use. Authorization determines what actions that identity may perform on resources.

| Situation | Reasoning Path |
|---|---|
| Cannot assume/impersonate identity | Check trust, principal, token/credential, tenant/partition |
| Assume/impersonate succeeds, but an API returns denied | Check role permissions, resource scope, conditions, and other policies |
| API succeeds, yet no new data appears | Check collection settings, whether source emits data, latency, and query |
| Data arrives in the wrong place | Check organization/site, identity mapping, and integration entry |

AWS example: a role's trust policy may allow Datadog to assume the role, while its permission policy does not allow reading a target service. Those two parts must be checked separately.

Google Cloud example: a principal may be allowed to impersonate a service account, yet the service account lacks permissions to read metrics in the target project. Regenerating tokens will not fix the missing IAM scope.

A denied error on a specific API is concrete evidence. Do not replace it with guessing “key is broken” and repeatedly recreating credentials.

## 3. Design a Data Contract Before Granting Permissions

A small collection contract might look like:

```text
Goal: VM CPU and status for the lab environment
Sources: cloud metrics and resource metadata
Scope: one account/project/subscription or selected resource group
Identity: dedicated role/service account/service principal
Out of scope: database contents, secret payloads, application logs
Target Datadog: specific organization and site
Owner: operations team and IAM administrator
Evidence: a new metric, accurate metadata, out-of-scope sources uncollected by design
```

Saying “read-only monitoring” is insufficient because readable data varies widely:

| Readable Data Type | Level of Information Exposed |
|---|---|
| Metrics | Load, capacity, usage, and system activity |
| Resource metadata/tags | Service names, topology, ownership, environment |
| Logs | Payloads, errors, identifiers, or application content |
| Configuration/IAM metadata | Permission relationships, endpoints, and architecture configs |
| Secret payloads/data plane | Credentials or direct business data |

Do not use a role whose name contains Viewer/Reader as proof it only reads what the team agreed upon. Inspect actual actions/permissions, scope, and inheritance.

Each new feature—such as resource inventory, cloud security, log archiving, or cost collection—may add permission requirements. Evaluate against the new goal rather than silently expanding the original role.

## 4. AWS: Role Delegation Has Two Main Parts

With the integration-supported role delegation flow, you create an IAM role in your AWS account. Datadog is trusted to assume that role and use granted permissions to read AWS sources.

AWS separates principal/external ID details in the trust relationship from actions/resources in the permission policy. Role delegation avoids sharing long-term credentials of an IAM user with a third party. [AWS documentation on third-party role access](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_common-scenarios_third-party.html).

Illustrative trust policy model for the AWS commercial partition:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "AWS": "arn:aws:iam::<DATADOG_PRINCIPAL_ACCOUNT_ID>:root"
      },
      "Action": "sts:AssumeRole",
      "Condition": {
        "StringEquals": {
          "sts:ExternalId": "<EXTERNAL_ID_FROM_DATADOG_SETUP>"
        }
      }
    }
  ]
}
```

This is not a complete deployable policy. Obtain the principal, external ID, role/access type, and partition from the setup guide for your exact Datadog organization/site. Do not guess account IDs or reuse a principal from another partition.

The External ID must match between the trust policy and Datadog configuration. It helps constrain third-party access context; it does not grant permissions to read CloudWatch or any AWS service. AWS does not treat the external ID as a secret like an access key or password. [AWS explanation of external ID](https://docs.aws.amazon.com/en_en/IAM/latest/UserGuide/id_roles_common-scenarios_third-party.html).

## 5. AWS Permission Policies Must Match Collection Features

The permission policy governs which APIs the role can call once assumed. Datadog maintains current policies/guides for the integration, including permissions by collected data and optional features. [Datadog AWS Manual Setup Guide](https://docs.datadoghq.com/integrations/guide/aws-manual-setup/).

When reading a policy, check:

```text
Which actions support metrics?
Which actions support discovery/tags/resource metadata?
Which features require extra policies?
Which resource scopes can be narrowed per API support?
Which conditions apply to those actions?
Does the role have other attached/inline policies?
Who can modify the role and trust policy?
```

Do not strip every `Resource: "*"` by guessing an ARN. Some list/describe/monitoring APIs do not support resource-level scoping the same way; narrowing incorrectly can drop data. Conversely, do not use one wildcard-needing API as an excuse to attach admin permissions across all services.

Review the permission list by feature group needed. If using a narrowed custom policy, document the rationale and a coverage evidence suite to catch missing permissions when the integration evolves.

Effective permissions also depend on policies/conditions at other layers, such as organization controls or permissions boundaries. An Allow on the role does not override an explicit deny applying to the request.

In Datadog, authentication errors and API permission errors can be reported separately on the integration. Cross-check Issues against the actual policy; do not attach AdministratorAccess just to make warnings disappear.

## 6. Google Cloud: Service Accounts and Impersonation Permissions

A service account is an identity for workloads/services. In the current Google Cloud integration flow, Datadog can use service account impersonation: Datadog's principal is authorized to obtain short-lived credentials for the service account and call APIs with that account's permissions. [Datadog Google Cloud Integration Documentation](https://docs.datadoghq.com/integrations/google_cloud_platform/).

Separate two relationships:

```text
Datadog principal
  → allowed to impersonate a specific service account

That service account
  → holds required roles on monitored projects/folders/orgs
```

Google distinguishes a role allowing creation of short-lived credentials, such as Service Account Token Creator, from a role only allowing attaching a service account to a resource. Do not swap them just because both mention service accounts. [Service account authentication roles documentation](https://docs.cloud.google.com/iam/docs/service-account-permissions).

Scoping principles:

| Binding | Scope to Review |
|---|---|
| Who can impersonate the account? | Only the target service account, not every account if unnecessary |
| Where can the account read metrics? | Authorized projects/folders/orgs |
| Which resources can the account discover? | Metadata scope matching collection settings |
| Who can edit policies or create keys? | Account admin permissions and indirect ability to use it |

A service account residing in project A can still be granted permissions in project B. Where the account was created does not restrict what data it can read. Inspect all relevant role bindings, including inherited ones.

## 7. Google Cloud Project Discovery Can Expand via Hierarchy

Datadog defines roles for monitoring/compute/assets and discovery per configuration. Granting at an individual project differs from granting at a folder or organization: inherited scope can include projects added in the future.

Team-designed examples:

| Design | Impact to Understand |
|---|---|
| Service account has permissions only in lab project | Fixed scope and easier to audit |
| Roles on a folder holding multiple projects | Can auto-expand with hierarchy changes |
| Roles on an organization | Large scope, requiring matching ownership and review process |
| Enabling org/folder-level resource collection | May require different permissions and data than project metrics |

Do not treat the project list visible today as proof IAM scope cannot grow. A folder granted a role can receive a new project without recreating the service account.

Required APIs must also be enabled by design. Missing Monitoring/Resource Manager/Asset APIs or quota attribution can resemble permission errors at certain stages; read the specific error before expanding roles.

A solid review records both IAM scope and Datadog collection scope. Those two sets may differ, but any difference should be intentional rather than accidental misconfiguration.

## 8. Azure: Identity, Role Assignment, and Scope

In Azure, an app registration/service principal defines the application identity, while a role assignment binds the principal to a role at a scope. Tenant ID, application/client ID, and principal object ID serve different functions; do not confuse them simply because all are UUIDs.

Azure RBAC expresses who can do what and where, with scopes such as management group, subscription, resource group, or resource per support. [Azure RBAC Documentation](https://learn.microsoft.com/en-us/azure/role-based-access-control/overview).

The current Datadog Azure flow offers multiple setup methods, including app registration with supported secretless authentication or a client secret. Current guidance describes Monitoring Reader on scopes to monitor; permissions of the person running setup differ from the runtime principal. [Datadog Getting Started with Azure](https://docs.datadoghq.com/getting_started/integrations/azure/).

When reusing an existing app registration, verify:

```text
Correct tenant and client identity
Which principal object receives the role assignment
Monitored subscription/management group or scope
Effective roles and inheritance
Authentication method Datadog is using
Secret/certificate/federated config if applicable
Features requiring additional permissions
```

Do not grant Owner or Contributor to the runtime collector just because the person running a quickstart needed permissions to create resources or assign roles. Nor should you assume metadata read roles grant read access to all data planes, logs, or storage contents.

With the Azure Native integration and app-registration integration, read the guide for the feature you use before adding a second connection. The two paths can serve different goals or create confusing scope/collection overlaps if configured unintentionally.

## 9. “Service Account” Has More Than One Meaning

Within an observability architecture, this term can refer to several distinct identities:

| Identity | Where Permissions Are Controlled |
|---|---|
| Google Cloud service account | Google Cloud IAM |
| Kubernetes ServiceAccount | Kubernetes API authentication/RBAC |
| Workload cloud identity bound to a pod | Mapping/federation plus cloud IAM |
| Datadog service account | Datadog permissions and automation credentials |
| Azure service principal/managed identity | Microsoft Entra identity and Azure RBAC |

A Kubernetes ServiceAccount that can read pod metadata does not automatically gain permissions for CloudWatch, Google Cloud Monitoring, or Azure Resource Manager. Conversely, a cloud role reading metrics does not automatically allow reading Kubernetes Secrets.

The phrase “workload identity federation” also appears across multiple products. A cloud identity flow used by a workload to call cloud APIs differs from Datadog intake authentication or Datadog calling the cloud. Check the caller, token issuer, audience, mapping, and destination of the exact mechanism.

When drawing architecture diagrams, write the full identity name alongside the side it authenticates to. A box labeled only “SA” easily hides that two systems use two completely different accounts.

## 10. A Datadog API Key Does Not Replace Cloud IAM

An Agent flow typically uses a Datadog API key to send telemetry into an organization, whereas the application/collector may need a separate identity to read sources. Application keys serve the Datadog API with associated scopes and permissions; do not use them as cloud credentials. [Datadog API and Application Keys](https://docs.datadoghq.com/account_management/api-app-keys/).

Example:

```text
Cloud integration pull:
Datadog identity/trust → cloud APIs → Datadog data

Agent push:
Agent reads local/sources per its permissions → Datadog intake

Monitor-management automation:
Datadog API credentials + permissions → monitor resources
```

A valid Agent API key will not fix a cloud API `AccessDenied` error. Changing an IAM role will not fix an Agent sending to the wrong Datadog site. Putting an app key into every application will not make tracing work either.

Keep credentials scoped to purpose. Automation that only manages monitors does not need to reuse a log forwarder's secret; a cloud metrics integration does not need an application deployment role.

If using a keyless/federated intake mechanism supported by Datadog, still verify its specific mappings and permissions. Do not assume all Agent types, providers, and ingest paths share identical support.

## 11. Collection Filters Differ from Authorization Limits

Three layers are commonly confused:

| Layer | Example | Effect |
|---|---|---|
| IAM/RBAC scope | Role only has permissions on selected project/subscription | Limits cloud permissions per provider model |
| Collection configuration | Selecting regions, service namespaces, tags, or resource filters | Determines what the integration attempts to collect per config |
| Query/dashboard filter | Viewer filters `env:prod` | Changes only the visible result in that query |

If a role has permissions across an entire account while Datadog only collects resources tagged `env:lab`, that filter is a collection policy. It does not revoke the role's permissions on other resources.

A dashboard filtering by environment is not a permission boundary between teams either. Users with broader query rights can construct other queries depending on product access controls.

If the requirement is to prevent the identity from accessing a resource set, design authorization at the provider according to real capabilities. If the requirement is to keep a data type out of Datadog, configure appropriate collection/log routing/processing. If the requirement is restricting viewers, use Datadog access controls by data type.

Do not swap one layer for another and claim scope is restricted. Document where each boundary is enforced and how it is verified.

## 12. Metrics, Metadata, Logs, and Secret Payloads Are Different Scopes

A feature needing only metric values may still need list/describe calls for discovery and tagging. From that, do not conclude it needs object contents, database records, or secret values.

Examples distinguishing actions by meaning:

```text
Listing secret metadata differs from reading secret payloads
Reading resource tags differs from reading file/object contents
Viewing log group names differs from reading log records
Reading metric metadata differs from querying every log workspace
```

Action names must be checked in provider documentation; a `Get` or `List` prefix or the word Reader is not an exact data classification.

Log collection requires additionally designing destinations, subscriptions/sinks, forwarder identities, and read/write permissions at each hop. A green metrics integration does not prove the log path has sufficient permissions or is scoped to the right sources.

Cost/security/resource inventory features may also require different permissions and data than baseline metrics. Before enabling them, document the new data type, source scope, identity, and corresponding Datadog access policy.

## 13. Long-Lived Credentials and Identity Lifecycle

Prefer role/impersonation/secretless mechanisms supported by the integration and environment. They reduce the need to distribute long-term keys, though they do not eliminate reviewing trust and identity permissions.

For service account keys, Google recommends limiting key creation/usage when suitable alternatives exist and tightly managing lifecycles if keys must be used. Anyone holding the key can exercise the account's permissions within allowed scope. [Best practices for managing service account keys](https://docs.cloud.google.com/iam/docs/best-practices-for-managing-service-account-keys).

If using time-bound credentials:

| Milestone | What to Manage |
|---|---|
| Creation | Owner, purpose, scope, and storage location |
| Distribution | Only to the exact components that need it |
| Operation | Expiration, auth errors, fresh ingest signals |
| Rotation | Update consumers and prove the new credential works |
| Revocation | Assess impact, decommission, and clean up related mappings/bindings |

Do not treat a new version appearing in a secret store as proof of successful rotation. Fresh data must flow through the exact consumer via the reload/restart/refresh mechanism that component supports.

Changing trust relationships or external IDs can also interrupt collection. Save a configuration rollback plan and timeline; do not repeatedly regenerate credentials while waiting for propagation or a new crawl.

## 14. Setup Privileges Differ from Runtime Privileges

A quickstart might create roles, app registrations, Secrets, log subscriptions, or supporting resources. The person/pipeline running it needs permissions for those setup actions; the collector does not necessarily need to retain them.

Responsibility separation table:

| Job Role | Permissions to Evaluate |
|---|---|
| IAM/platform admin | Create/edit trust, assign roles and policies |
| Integration operator | Configure connections, filters, and view status |
| Runtime collector | Read sources or send data per contract |
| Data viewer | View observability data within permitted scope |
| Management automation | Specific actions like updating monitors, not all configurations |

One person may wear multiple hats in a lab, but configured identities should still reflect separation of duties. Do not leave long-running automation using the original creator's personal identity if the organization has suitable service mechanisms.

For setup scripts/templates, read the resources, policies, and feature toggles to be created before running. While learning, inspect the plan/render output or concrete template; never assume a “fix permissions” button only changes UI state.

## 15. Diagnosing Missing Data Layer by Layer

| Symptom | First Check |
|---|---|
| AWS `AssumeRole` fails | Role ARN/name, trust principal, external ID, partition, and applicable policies |
| AWS authenticates, but API denied | Actions/resources/conditions, boundaries, or organization denies |
| GCP impersonation fails | Principal and permissions on the service account, API/token flow |
| GCP misses only one project | Scope bindings/inheritance, project discovery, APIs, and filters |
| Azure authentication fails | Tenant/client identity and auth method/credential |
| Azure misses one subscription | Role assignment at scope, inherited permissions, and collection selection |
| Only logs are missing | Log route, destination/forwarder permissions, and source selection |
| Agent cannot send | Datadog site/intake credential/network, not only cloud IAM |
| Dashboard empty while integration has data | Query tags, timeframe, metric source, and access controls |
| One user sees data while another cannot | Datadog permissions and product-specific controls |

Datadog provides an AWS troubleshooting guide distinguishing authentication, missing permissions, and other policy impacts. IAM changes also take time to propagate and for the integration to re-crawl; UI status may not reflect them immediately. [Datadog AWS Integration Troubleshooting](https://docs.datadoghq.com/integrations/guide/aws-integration-troubleshooting/).

Record error codes, actions, resources, caller identity, and timestamps after redacting secrets. Only grant additional permissions once tied to a needed collection feature and authorized scope.

A successful test using your admin account does not prove the Datadog identity has equivalent permissions. If testing via CLI, identify the effective principal of that command.

## 16. Verify Both Required Data and Unexpanded Scope

A lab exercise can use just one provider and one test scope rather than connecting all three clouds.

Steps:

1. Write the metrics/metadata collection contract and lab scope.
2. Identify the identity/trust/auth method per current integration docs.
3. Build a role/action table by feature, separating setup from runtime.
4. Inspect the intended configuration with an appropriate tool/plan before applying.
5. Connect the authorized scope and observe integration status.
6. Prove a new metric and accurate metadata from the lab resource.
7. Cross-check out-of-scope sources via policy/configuration, or an appropriately authorized check.
8. Document boundaries and revocation/rotation steps.

Do not attempt to read payloads outside authorized scope just to “prove deny.” Policy analysis/simulation and team-controlled test resources help evaluate boundaries without pulling real out-of-goal data.

Success evidence includes both fresh data and a permission explanation. “Integration connected” only proves part of the link; a service, region, or data type may still be missing.

## 17. Reviewing Permission Changes with a Concrete Example

Suppose a team only needs VM metrics from lab project A, then wants to add project B.

An easily reviewable change:

```text
Before: service account reads project A
After: add required permissions on project B
Reason: expand monitoring to new lab VM group
Unchanged: identity owner and data goal
Collection: add B within agreed scope
Verification: new metrics from A and B with right project tags
Revocation: remove binding on B and adjust collection when lab ends
```

Avoid solving this by granting an organization-level role if the target is just one additional project. If folder-level is chosen for future auto-expansion, document that as a scope decision and evaluate current and future child projects.

An equivalent AWS example is adding permissions/APIs for an explicit feature instead of swapping the monitoring role for AdministratorAccess. An equivalent Azure example is a scoped role assignment rather than granting subscription-wide Owner to fix one denied API.

A good permission review describes what readable data changes, rather than merely listing role names.

## 18. Read Permissions in Datadog Are the Final Layer to Design

Once data leaves the cloud source and is stored in Datadog, revoking the cloud role does not automatically delete ingested history or replace Datadog user permissions.

Datadog provides RBAC/custom roles and product/resource-level access controls. Capabilities must be checked for the data types in use; do not assume one generic role expresses every fence by account/tenant/tag. [Datadog Access Control Documentation](https://docs.datadoghq.com/account_management/rbac/).

Questions:

```text
Who can edit cloud integrations and collection scope?
Who can view collected metrics, resource metadata, or logs?
Who can change processing/indexing/retention per product?
Which automations can query or create monitors from the data?
Is a separate organization or specific granular access config needed?
```

A narrowly shared dashboard does not replace an overall data access policy. A `team:payments` tag does not automatically isolate that team's data either.

If a requirement prohibits sensitive data from leaving the source, solve it before or within the authorized collection path. Do not rely on post-ingest UI permissions to undo data having been sent.

## 19. Auditing, Revocation, and Drift Management

Permissions can drift after initial setup: provider policies get updated, scope hierarchies gain new projects/subscriptions, credentials expire, or new features require different permissions.

The record should contain:

| Field | Purpose |
|---|---|
| Identity/role/principal IDs | Identify the exact entity without recording secrets |
| Trust/auth method | Understand who can use the identity and by what mechanism |
| Policies/bindings and scope | Review effective permissions and inheritance |
| Feature/data contract | Tie permissions to collection goals |
| Owner/revision | Know who manages it and where changes originate |
| Last verification | Most recent verified data/evidence |
| Rotation/revocation procedure | End or restore the connection in a controlled manner |

Use provider audit records to cross-check callers/actions when needed, per configured logging. Do not assume all read APIs appear in the same audit log type or retain full history.

When decommissioning, handle connections, trust/bindings, secrets, and secondary collection sources per actual dependencies. Do not delete a shared service account before knowing all other consumers.

After revocation, confirm collection stops as expected and distinguish historical data from new data. A graph still showing old points does not prove the identity can still access the cloud.

## 20. Pitfalls to Avoid and Lab Exercise

| Pitfall | Correct Understanding |
|---|---|
| Datadog API key grants cloud read permissions | Cloud identity and intake credential are two layers |
| Valid role trust means every API is allowed | Check permission policy and scope |
| External ID is the role's password | It is a trust condition, not a secret/password |
| Token Creator means Monitoring Viewer | Impersonation permissions differ from data permissions |
| A service account in project A can only read A | Check bindings across all relevant scopes |
| A KSA has cloud permissions just from sharing an account name | Requires identity mapping/federation and matching IAM |
| Runtime collector needs deployer privileges | Separate setup privileges from collection privileges |
| Tag filter is an IAM boundary | Distinguish authorization, collection, and query |
| Reader/Viewer means no sensitive data | Inspect actual permissions and data types |
| Admin CLI test succeeding means integration is authorized | Verify the principal of the test |
| Rotation done once secret store has a new version | Verify consumer and new data |
| Revoking cloud role deletes Datadog data | History and access controls have separate lifecycles |
| Granting broad permissions until warnings vanish means done | Address the specific action/feature/scope |
| Keyless means no trust review needed | Trust/mapping still governs identity permissions |

Lab exercise: choose a lab integration and diagram caller → identity → role/binding → resource scope → Datadog organization. Build a table of data to collect, corresponding permissions, and inherited permission sources. Verify a new metric, explain one access boundary enforced at the provider and one boundary enforced in Datadog. The output should show you understand permission boundaries, not merely that you produced a green connection.