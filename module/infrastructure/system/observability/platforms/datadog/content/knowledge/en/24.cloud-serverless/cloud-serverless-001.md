# Connecting AWS, Azure, and Google Cloud by Observability Scope

A platform might run virtual machines on AWS, databases on Azure, and an event-processing service on Google Cloud. Connecting all three clouds to Datadog lets operations teams view data in one place, but the value of the connection depends on choosing the right resources and signals.

For example, the question “why is the checkout flow slow?” requires data from the components participating in the checkout flow. Collecting an entire test environment as well does not automatically make the answer clearer. Conversely, if a dependent database is missed or the wrong subscription is selected, the dashboard still has charts, yet it does not represent the system under investigation.

This lesson belongs to the **Cloud and Serverless** section of the Datadog curriculum. The goal is to design and verify a clearly scoped cloud connection as the foundation for correlating metrics, logs, APM traces, dashboards, and alerts.

## 1. Learning Outcomes

After this lesson, you can:

- Translate an operational requirement into a list of accounts, subscriptions, projects, regions, and services to observe.
- Distinguish between cloud access permissions, collection filters, and query filters in Datadog.
- Describe the appropriate connection path for AWS, Azure, and Google Cloud.
- Separate the decision to collect cloud metrics from decisions to forward logs or install instrumentation.
- Verify included resources, excluded resources, and data appearance latency.
- Document ownership, how scope changes are handled, and cost-generating components.

You do not need all three clouds to complete the lab. You can pick one cloud you currently use, then apply the same decision-making approach to the other two.

## 2. Start from the Operational Question

Before opening the integration configuration page, write one sentence describing the need:

> The checkout team needs to detect errors and latency across production components serving checkout in the active operating region, while identifying the owning team for each component.

From this sentence, build a concrete checklist:

| Question | Example Answer for the Lab |
|---|---|
| Which system to observe? | Checkout API, payment queue, transaction database |
| Which environment? | Production |
| Which clouds and management scopes? | One AWS account, one Azure subscription, and one Google Cloud project |
| Which regions? | The regions actually running checkout-flow resources |
| First signal? | Cloud service metrics and resource identity metadata |
| Additional signals? | Logs of components needing investigation; traces once an instrumentation method is chosen |
| Who handles missing data? | Platform owns the integration; checkout confirms resources and application behavior |

This list serves as both configuration input and acceptance criteria. A “green integration” only proves part of the connection path. It does not prove every component in the checkout flow has data.

A good scope must describe both what is included and what is excluded. For example, “include production project A; exclude test project B” is verifiable. “Only collect important things” is not enough to configure or evaluate results.

## 3. Three Scope Layers That Must Be Distinguished

### 3.1. Accessible Scope

This is the boundary determined by cloud IAM, role assignments, trust relationships, and policies.

For example, an identity may be granted permission to read monitoring information in one subscription. If that identity is later granted broader permissions at a higher management level, the set of accessible resources changes even though the dashboard is untouched.

The question to answer is:

> Which integration identity is allowed to perform which actions, on which cloud scope?

### 3.2. Selected Collection Scope

These are the choices inside the integration: connected accounts or projects, regions, service groups, resource filters, metric types, and enabled collection features.

An identity having broader permissions than the selected dataset does not mean the integration fetches all data within those permissions. However, the broader permission scope still exists. Collection filters do not replace access permission design.

The corresponding question is:

> Among what the identity can read, which part is the integration configured to collect?

### 3.3. Displayed Query Scope

A dashboard with an `env:production` filter only changes the data displayed by that query. It does not automatically stop collecting staging data or revoke cloud permissions.

| Action | Primary Layer Changed |
|---|---|
| Modify a role assignment or IAM policy | Access permissions |
| Reselect regions or services in the integration | Collection |
| Modify log filters in the forwarding pipeline | Log collection |
| Select an environment variable value on a dashboard | Query |
| Add a tag to a resource using tag-based filtering | Can change which resources are selected for collection |

When investigating missing data, identify the right layer before making changes. If the issue is permissions, extending the dashboard time range will not fix it. If the issue is the query, granting more cloud permissions may introduce unnecessary changes.

## 4. Cloud Integration, Logs, and APM Are Separate Decisions

Cloud integrations typically provide data published by the cloud platform via APIs along with resource metadata. This data is useful for viewing the state of managed services, but it does not replace all data from inside the application.

In AWS, for example, Datadog can collect CloudWatch metrics without installing the Agent on EC2. Instrumentation inside the workload adds observability that external CloudWatch data does not provide. Region and service selections are also managed in the AWS integration configuration. [Datadog AWS Integration Documentation](https://docs.datadoghq.com/integrations/amazon_web_services/).

Use the following table for planning:

| Need | Data Path to Consider | Expected Evidence |
|---|---|---|
| Monitor cloud resources | Integration pulls metrics and metadata per configuration | Metrics tagged with the right resource ID |
| Find service error messages | Separately configured log forwarding path | A verification log from the right source |
| View a request across multiple services | Runtime-appropriate instrumentation and trace delivery path | A trace containing spans of the verification flow |
| View processes or resources inside a VM | Agent and corresponding capabilities | Host-internal data needed for monitoring |
| View cloud costs | Corresponding product setup and billing source | Cost data for the right account and period |
| Collect resource configuration for other features | Resource collection options and corresponding permissions | Selected resource types, data fields, and purpose |

The table is a way to divide responsibilities during design. Not every row needs to be enabled in the initial connection.

A reasonable pilot can start with metrics from one cloud service and one resource group. After verification, the operations team adds logs or instrumentation based on remaining investigative questions.

## 5. Identify the Right Management Unit in Each Cloud

| Item | AWS | Azure | Google Cloud |
|---|---|---|---|
| Unit to identify clearly | AWS account | Tenant and subscription | Project, possibly inside a folder and organization |
| Additional partitioning | Region and global-scope services | Region, resource group, and resource type | Region, zone, and resource type |
| Identity in common integration approach | IAM role with an appropriate trust relationship | App registration and service principal | Service account with a binding allowing Datadog to use the identity |
| Common pitfall | Role in the right account, but wrong region selected | App registered in the right tenant, but missing assignment on target subscription | Service account resides in project A, but needs read permissions in project B |
| Risk of unintended expansion | Connecting additional accounts or enabling extra features | Permissions inherited from a management group | Project discovery by folder or organization |

Do not use display names as unique identifiers. Two subscriptions can have similar names; a project has a name, a project ID, and a project number. In the connection record, document the stable identifier required by the configuration step.

Similarly, the Datadog **organization** and Datadog **site** must be determined upfront. Implementers must make sure they are configuring the target organization using parameters and instructions for that specific site. Copying details from another organization can cause the connection to fail or send data somewhere unintended.

## 6. Prepare a Scope Manifest Before Connecting

The example below is a **planning document**, not a valid configuration to paste directly into Datadog, Terraform, or a cloud CLI:

```yaml
purpose: Monitor cloud dependencies of the checkout flow
owner_team: platform-observability
application_team: checkout
datadog_target:
  organization: production-operations
  site: site confirmed in the Datadog account
signals:
  cloud_metrics: enabled
  log_forwarding: not deployed in phase one
  application_traces: separate plan
  installation_management: not selected in phase one
scope:
  aws:
    account_id: "<AWS_ACCOUNT_ID>"
    regions:
      - ap-southeast-1
    services:
      - service selected for the pilot
  azure:
    tenant_id: "<TENANT_ID>"
    subscription_ids:
      - "<PRODUCTION_SUBSCRIPTION_ID>"
  google_cloud:
    project_ids:
      - "<CHECKOUT_PRODUCTION_PROJECT_ID>"
acceptance:
  included_resource: verification metric present with right identifier
  excluded_resource: no data emitted on the collection path under test
  identity_owner: owner assigned for permissions and credential lifecycle
```

Values inside `<...>` are placeholders to replace with lab environment details. Do not put secrets, private keys, or tokens into this manifest.

The manifest separates “what to observe” from deployment tool syntax. When translating to IaC, map each choice to attributes supported by the provider or API version in use; do not assume the manifest's field names are the product's field names.

## 7. Connect AWS by Account, Region, and Service

### 7.1. Choose the Setup Method

For commercial AWS, role delegation is a common setup path: an IAM role and policy are created in the account to observe; the trust policy uses the appropriate principal together with the External ID issued by Datadog. The External ID is not a Datadog API key. Partitions and sites have different support conditions, so choose the right setup path from current documentation. [AWS Manual Setup Guide](https://docs.datadoghq.com/integrations/guide/aws-manual-setup/).

In the pilot, record:

1. The AWS Account ID being connected.
2. The role used and who manages it.
3. The regions to collect.
4. Which cloud services are selected.
5. One in-scope resource and one out-of-scope resource.
6. Any additional options intentionally enabled.

This information allows correlating a chart back to its source. Simply writing “AWS connected” is insufficient when multiple production accounts exist.

### 7.2. Distinguish Connection from Installation Management

The current CloudFormation flow includes an option letting Datadog manage instrumentation installation on AWS resources. When **Grant Datadog permission to manage installations** appears, it may be pre-selected and add write permissions. If this rollout only collects cloud metrics, actively uncheck installation management permissions. Do not select **Install on all resources** unless you intend to modify workloads. [Getting Started with AWS](https://docs.datadoghq.com/getting_started/integrations/aws/).

The key point is that two identities or permission sets serve two distinct moments:

- The deployer user or pipeline needs permissions to create integration components.
- The runtime identity needs permissions corresponding to the selected features.

Do not assume every permission used by the deployer needs to exist on the runtime identity. Likewise, do not describe a stack that installs software as “read-only” simply because the initial user goal is collecting metrics.

### 7.3. Verify AWS Scope Using a Resource Pair

Suppose the pilot selects one production account and one region. Prepare:

| Resource | Expected State |
|---|---|
| Resource A of a selected service, in the selected region | Appropriate data appears after the wait period |
| Resource B outside the selected region, same account | Excluded by the region scope of the collection path under test |
| Resource C in an unconnected account | Not part of this connection |

For global-scope services, do not mechanically apply the same region rules as regional resources. Determine how that service is represented in the integration before using it as a control sample.

If Resource B still appears, determine whether it is new metrics, metadata, historical data, or data from an Agent or another integration. Seeing a resource name on a screen does not prove the metric filter is being ignored.

## 8. Connect Azure by Tenant and Subscription

### 8.1. Choose Identity and Subscription Scope

The app registration method enables Azure integration across Datadog sites. Datadog currently recommends Secretless Auth where supported; some sites and sovereign clouds require a Client Secret. With a Client Secret, manage expiration and the secret value; the secret ID does not replace the secret value when the configuration step asks for a credential. [Getting Started with Azure](https://docs.datadoghq.com/getting_started/integrations/azure/).

In the team manifest, distinguish:

| Identifier | Purpose of Recording |
|---|---|
| Tenant ID | Identifies the identity directory |
| Application/client ID | Identifies the configured app |
| Subscription ID | Identifies the resource scope to observe |
| Service principal and role assignment | Defines effective permissions in Azure |
| Credential or federation relationship owner | Owns authentication lifecycle |

An app named “datadog-production” does not by itself prove the app only has production permissions. Actual scope must be confirmed from role assignments and integration configuration.

For permissions granted at a management group, consider both currently inherited subscriptions and subscriptions added later. The identity management team and cloud owners should explicitly agree whether that inheritance is intentional.

### 8.2. Treat Permissions and Collection as Two Related Configurations

The Azure integration discovers resources within subscriptions accessible to the identity and collects Azure Monitor data along with corresponding metadata. Deploying via the standard method or Azure Native does not change the underlying Azure APIs used to retrieve data. [Azure Advanced Configuration](https://docs.datadoghq.com/integrations/guide/azure-advanced-configuration/).

Therefore, acceptance should have two separate pieces of evidence:

- The identity has permissions on the exact target subscription.
- Selected resources actually emit metrics visible in Datadog.

If the team only wants to observe the checkout subscription, do not treat a successful tenant sign-in as proof that both conditions are met.

### 8.3. Do Not Assume All Tag Filters Use AND Logic

A multi-tag string can be interpreted by a product using OR, AND, or a specific exclusion rule. When configuring, read the description of the exact input field in use.

The example below illustrates a conceptual mistake, not deployment syntax:

```text
Intent:
  observe = enabled AND env = production

Expression entered into an OR-evaluated field:
  observe:enabled,env:production

Logical outcome:
  Selects resources matching either condition.
```

A production resource without the collection-opt-in tag may still be selected if that field applies OR. Therefore, test with at least one resource matching only the first condition and one matching only the second condition.

Do not use metric filter test results to conclude log filters are correct. Logs require a separate forwarding path and source selection rules. From the Azure integration page, follow the appropriate log setup guide instead of assuming connecting the app automatically creates all log routes. [Azure integration and related setup guides](https://docs.datadoghq.com/integrations/azure/).

## 9. Connect Google Cloud by Project and Inheritance Level

### 9.1. Separate Where the Service Account Lives from What Is Observed

A service account might be created in an operations-tooling project while the resources to observe reside in the checkout project. Do not infer monitoring scope from the project portion of the service account's email address.

There are two design decisions:

- Select individual projects when you need strict control over a small, explicit list.
- Select folder or organization scope when you want to manage project discovery by organizational structure while accepting impact on new projects within that scope.

Current documentation requires the necessary APIs to be enabled on each project to be monitored. Having APIs enabled in the project hosting the service account does not satisfy the requirement for target projects. Identity and scope configuration follows the setup flow provided by Datadog. [Getting Started with Google Cloud](https://docs.datadoghq.com/getting_started/integrations/google_cloud/).

An inventory table should look like:

| Component | Example Role in the Lab |
|---|---|
| Project `ops-tools` | Hosts the service account |
| Project `checkout-prod` | Holds observed resources |
| Project `checkout-sandbox` | Out-of-scope control resources |
| Production folder | Selected only when applying folder-level scope |
| Datadog principal and binding | Allows the authentication path to use the identity per guide |

These names are illustrative only. You do not need to create another project if your current architecture already manages identities appropriately.

### 9.2. Configure and Verify Against Two Failure Categories

Split verification into two groups:

1. **Authentication:** Can Datadog use the configured identity?
2. **Authorization and data sources:** Can the identity read target projects, are required APIs enabled, and do resources emit data?

Granting broader permissions is not the default fix for every error. For example, data might be missing because a project was not selected or an organization policy blocks access. Integration error logs should indicate which step failed before changing permissions.

For project scope, avoid duplicate connections to aggregation paths already pulling data from the same source. Record which path brings each source project into Datadog, especially when the environment uses a Cloud Monitoring metrics scope. Inspect source architecture before interpreting increases in series counts or resource totals.

### 9.3. Metrics and Logs Follow Two Paths

The Google Cloud integration pulls metrics from Cloud Monitoring. The log path is configured separately; current guidance uses Cloud Logging, Pub/Sub, and Dataflow to send data to Datadog. Inclusion or exclusion filters for logs live on that forwarding path. [Google Cloud Log Forwarding Setup](https://docs.datadoghq.com/logs/guide/google-cloud-log-forwarding/).

Implication for the lab: successfully connecting a project for metrics is not proof that logs exist. If the goal is only cloud metrics, do not build a log pipeline yet. If the goal includes logs, run a separate test from source log to received event in Datadog.

When selecting metrics for a Google Cloud service, cross-check supported resource types and metrics rather than only looking for a built-in dashboard. Integration coverage can evolve by cloud service; specific metrics and resource IDs are the basis for verifying the lab. [Datadog Google Cloud Integration](https://docs.datadoghq.com/integrations/google_cloud_platform/).

## 10. Distinguish Authentication Values

A common implementation mistake is seeing several fields named “key”, “ID”, or “account” and pasting a familiar value into the wrong place.

| Value | How to Understand It |
|---|---|
| Datadog API key | Credential for ingestion paths or setup operations that require it |
| Datadog application key | Credential for authorized management API operations; distinct from API key |
| AWS External ID | Value participating in the role delegation trust condition |
| AWS role ARN | Role identifier in AWS |
| Azure tenant ID | Tenant identifier, not a secret |
| Azure client ID | Application identifier, not the client secret value |
| Google Cloud service account email | Service account identifier, not a private key |

In the record, note a reference to where the credential is managed rather than copying credential values. Ownership must also be clear: which team handles an expired secret, modified trust, disabled service account, or revoked permissions?

With federation or trust-based methods that do not store a long-lived secret in Datadog, you still must manage identity and binding lifecycles. “Not having to rotate a client secret” does not mean “no authentication configuration remains to operate.”

## 11. Post-Connection Verification Procedure

### Step 1: Pick a Resource with Known Activity

Use a resource you can inspect directly in the cloud console. Confirm its identifier, environment, region, and a metric that actually has data at the source.

Do not use a newly created resource with no workload as your sole evidence. Without source data, you cannot distinguish “integration missed it” from “source has not emitted data points yet.”

### Step 2: Find the Metric and Cross-Check Identity

In Datadog, search for the corresponding service metric. Start by filtering by the stable resource identifier or tags confirmed to appear; only then add expected business tags.

This sequence catches cases where data arrived but `service` or `env` tags were not mapped as intended.

Cross-check:

- Account, subscription, or project.
- Resource ID, resource name, and region.
- Metric name, unit, and statistic type.
- Time range and time zone being viewed.
- Grouping dimensions in the query.

If the console shows CPU average over one interval while Datadog shows maximum over another, two different charts do not prove one side is wrong.

### Step 3: Wait According to the Cloud Metrics Path

Per cloud metric delay documentation, default crawler intervals are described as around 10 minutes for AWS (with RDS around 3 minutes), around 2 minutes for Azure, and around 5 minutes for Google Cloud. These are collection intervals, not end-to-end latency guarantees. Provider publication delays, queues, and API limits can make total time longer. [Cloud Metric Delay](https://docs.datadoghq.com/integrations/guide/cloud-metric-delay/).

Therefore, record both the data sample timestamp and the time you observe it appear. Do not conclude “data loss” just because no new point appears a few seconds after saving the integration.

Wait times must also fit the specific metric. A metric that only updates on rare events or long intervals is not a good sample for quick connection verification.

### Step 4: Verify the Excluded Resource

Choose an active control resource that has data in the cloud but sits outside the designed scope.

Ask explicitly:

> Within the test time window, did the newly configured metrics collection path produce new data for the control resource?

This phrasing avoids confusing old data with new data, or logs forwarded via another pipeline with metrics from the integration.

### Step 5: Verify Additional Signals Separately

If the deployment includes logs, emit a verification event containing a non-sensitive marker ID and locate that exact event in Datadog.

If it includes traces, execute a verification request and find the request trace. Do not use cloud invocation counts to confirm that application-internal spans were collected.

### Step 6: Save Evidence Sufficient for Someone Else to Repeat

| Evidence | Details to Save |
|---|---|
| Connection | Organization, site, and integration identifier |
| Scope | Account/subscription/project, regions, services, filters |
| Positive resource | Resource ID and metric found |
| Control resource | Resource ID, exclusion reason, and outcome |
| Timing | Test window, source data timestamp, and appearance timestamp |
| Ownership | Team managing the integration and team verifying resources |
| Undeployed signals | Logs, traces, or other products outside this phase |

Evidence should let a colleague re-verify without having to ask “which account were you in at that time?”

## 12. How Do Tags Help Select and Correlate Data?

An operational tag set should answer: which environment the resource belongs to, which system it serves, and which team manages it.

Example:

```text
env:production
service:checkout
team:payments
cost_center:commerce
observe:enabled
```

This is an organization's illustrative vocabulary. Not every cloud resource automatically appears in Datadog with every tag intact as shown above. Verify tag names, normalization, ingested data types, and integration limits.

In particular, `service:checkout` attached to a cloud resource does not automatically prove every application span shares the same service name. Correlating metrics, logs, and traces requires consistency at each corresponding configuration point.

When tags are used to select resources for collection, changing a tag becomes a data-pipeline change. A sound operational workflow includes:

1. The application team specifies the resource and intended purpose.
2. The cloud management team confirms the tag is applied to the right target.
3. The observability team verifies selection results and data volume.
4. The change is recorded in the scope manifest.

Do not put secrets or user content in tags. For values varying per request, first determine whether they suit the signal type being stored; do not turn every transaction detail into cloud metric tags.

## 13. Costs Follow the Entire Data Path

When adding a cloud integration, consider at least three places where cost can arise:

| Cost Origin | What to Evaluate |
|---|---|
| Cloud provider | API calls, source services, forwarding resources, storage, and data transfer per chosen architecture |
| Intermediate pipeline | Compute, queues, batching, retries, and holding storage when egress fails |
| Datadog | Enabled products, ingested data types, and applicable usage policies |

Do not assume “cutting resources by 50%” always cuts total cost by 50%. Two resources can generate vastly different log volumes or metric series counts. A new log path can also introduce additional forwarding resources in the cloud.

In the pilot, observe these numbers before and after changes:

- Resources and service groups actually collected.
- Data volume per signal.
- Growth in forwarding pipelines, if any.
- Errors, retries, or data gaps.
- Usage metrics and relevant billing per organization governance sources.

Only compare periods with equivalent activity. A lower-traffic week does not prove a newly edited filter was the sole reason data decreased.

Options for Cloud Cost Management, security, resource collection, or installation management require their own objectives. Do not treat them as mandatory checkboxes for a successful metrics pilot.

## 14. Diagnosing Missing or Out-of-Scope Data

| Symptom | First Check | Next Evidence-Based Step |
|---|---|---|
| Connection reports authentication error | Organization/site, identity, trust, or credential | Fix the exact failing parameter or auth relationship |
| Connection works but misses a project/subscription | Selected list and permissions on target scope | Add the exact scope if agreed in the goal |
| Only one region is missing | Region configuration and resource's actual region | Fix region selection or verification sample |
| Metric exists, not found when filtering `service` | Actual tags on the time series | Fix mapping or query using verified tags |
| Metrics present, logs missing | Whether the log path is set up | Check each log forwarding hop |
| Logs present, traces missing | Whether runtime has instrumentation and trace delivery path | Test tracing with a specific request |
| More resources than expected | Scope inheritance, filter logic, and other collection paths | Identify the source before narrowing |
| Data is delayed | Source data, publication time, errors, or API limits | Distinguish source delay from collection error |
| Data stops after stable operation | Credential, identity, policy, and change history | Restore the specific component evidenced as changed |

During investigation, keep one sample resource and one comparison time window fixed. Changing the identity, adding projects, and editing dashboard filters simultaneously makes it hard to know which change solved the issue.

Do not open all permissions and filters just to make a chart appear. Pick a concrete hypothesis, change one relevant layer, and re-measure.

## 15. End-to-End Scenario: Checkout Running Across Three Clouds

Suppose checkout has three dependencies:

- A group of AWS resources serving the API and queue.
- An Azure database in the production subscription.
- A Google Cloud service processing post-transaction events.

The team also has sandbox resources in each cloud.

### 15.1. Phase One Design

| Cloud | Included in Pilot | Out-of-Scope Control |
|---|---|---|
| AWS | Production account, deployment region, and listed services | Resources in unselected accounts or regions |
| Azure | Production subscription confirmed by ID | Resources in unconnected sandbox subscription |
| Google Cloud | Explicitly selected production project | Sandbox project outside list or inherited scope |

Phase one collects cloud metrics and identity metadata. There is no requirement yet to deploy automatic instrumentation or forward all logs.

The team picks one metric with source data in each cloud. After cross-checking identity, units, timing, and control resources, they build a unified checkout-flow dashboard.

### 15.2. Detecting an Out-of-Scope Result

An Azure sandbox resource appears in a new query. Hypotheses include:

1. The sandbox subscription is also connected.
2. The identity has inherited scope and the integration is discovering beyond the manifest.
3. Resource-selection filters use different logic than the team assumed.
4. Data is coming from a different collection path.
5. The query is displaying historical data rather than just the test window.

The team inspects source identifiers and configuration in sequence rather than merely adding `env:production` to the dashboard. A dashboard filter might hide the resource from the screen, but it leaves the collection-scope question unresolved.

### 15.3. Adding Data for Investigation

Once metrics are in place, the application team still needs error messages inside one service and request time spent on the database.

These are two new requirements for log and trace paths. The team scopes log sources, chooses runtime-appropriate instrumentation, and verifies each signal. That way, each expansion has its own rationale, owner, and evidence.

## 16. Lab Exercise and Completion Criteria

### Task

Choose one cloud you have access to in a lab environment. Complete the following steps:

1. Write an operational question and identify related resources.
2. Draft a scope manifest specifying the Datadog organization/site, cloud identifiers, and signals.
3. Choose the identity method per current cloud integration documentation.
4. Confirm deployer permissions and runtime identity permissions.
5. Configure a small scope with one included resource and one control resource.
6. Locate the metric at the source, then verify it in Datadog after an appropriate wait.
7. Record actual tags, units, statistics, and time window.
8. Document the current deployment status of logs, traces, and other features.
9. Identify the team responsible for scope changes and authentication lifecycle.
10. Propose the next expansion step based on one remaining unanswered question.

If you do not have an environment yet, complete the design steps and create an evidence table with an “unverified” column. Do not mark “connected” when only the plan is complete.

### Completion Criteria

The lab meets requirements when another person can read your documentation and determine:

- Why the selected resources need to be connected.
- Which cloud identifiers are in scope.
- What role the runtime identity holds and who manages it.
- Whether filters sit at the permission, collection, or query layer.
- Which resources proved data presence and which tested exclusion.
- Which signals have been verified independently.
- How future changes to accounts, subscriptions, folders, projects, or tags will be reviewed.

The deliverable to save is a clearly scoped connection with clear evidence. This forms the basis for building dashboards, monitors, and cloud/serverless investigation workflows that accurately reflect the running system.