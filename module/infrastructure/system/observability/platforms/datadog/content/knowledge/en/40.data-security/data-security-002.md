# RBAC Permissions and Product-Level Data Restrictions

## 1. Goal: Grant Enough Permissions to Operate and Know What Scope Is Visible

In Datadog, an engineer might need to view metrics to recognize an incident, open traces to find a slow segment, read logs to understand an error, and then edit a monitor or dashboard. Those steps involve multiple data types and multiple distinct permissions. When designing access, you must answer both questions: **what is this person allowed to do** and **what data is this person allowed to see**.

This lesson belongs to the **Data Security** chapter, focusing on RBAC, resource permissions, and product-level telemetry restrictions. The goal is to build a verifiable access matrix that supports infrastructure and application observability without mistaking a UI filter for an access control boundary.

After this lesson, you should be able to:

- Distinguish functional permissions, resource permissions, and data permissions.
- Understand the effect when a user has multiple roles.
- Choose appropriate ways to restrict logs, APM traces, custom metrics, and RUM.
- Identify areas requiring separate inspection such as monitors, dashboard sharing, and APIs.
- Design test cases for both permitted and unpermitted scenarios.
- Clearly document remaining limitations when a product or feature does not yet support the desired restriction.

Team names, accounts, data, and results in this lesson are **simulated examples**. Feature details were checked against Datadog documentation as of 2026-11-29; verify current capabilities on your actual site and organization before applying.

## 2. Three Access Layers to Keep Separate

Datadog distinguishes RBAC for functional usage permissions, Granular Access Control for individual resources, and Data Access Control for tag-based telemetry. Credential scopes can further narrow API call permissions. These mechanisms must be evaluated together. [Creating Access Policies](https://docs.datadoghq.com/getting_started/access_for_enterprises/creating_access_policies/)

| Layer | Question | Example Team Request |
| --- | --- | --- |
| Functional permissions | Is using this action allowed? | Read logs, view replay, edit monitors |
| Resource permissions | Is viewing or editing a specific object allowed? | Edit checkout dashboard, view investigation notebook |
| Data permissions | Are these records or data series visible? | Checkout logs, payment traces |
| Identity and call channel | On whose behalf, through which channel, and with which scope? | UI user, automation calling API |

For example, the request "checkout engineers can edit the team's dashboard but cannot view payment logs" contains at least two decisions. Editing the dashboard relates to resources. Payment logs relate to data. A policy that satisfies only the first part has not completed the requirement.

Model for reading an access request:

```mermaid
flowchart TD
    A["Identity and organization"] --> B["Functional permissions from roles"]
    B --> C["Permissions on the requested resource"]
    C --> D["Product data restrictions"]
    D --> E["Scope and controls of the access channel"]
    E --> F["Observed result using a test identity"]
```

This diagram organizes the review. It does not replace product-specific detailed rules and does not describe Datadog's internal processing order.

A saved view with `service:checkout`, a dashboard that merely sets an `env:prod` variable, or a team filter helps focus investigation. If a user can change the query to open other data, that is not a permission-enforced data restriction.

## 3. RBAC and the Effect of Multiple Roles

Datadog provides default roles and supports creating custom roles. Users receive the permissions of the roles assigned to them; when holding multiple roles, permissions are additive. Roles in parent and child organizations are not automatically shared. Someone with `user_access_manage` can create or edit roles. [Access Control](https://docs.datadoghq.com/account_management/rbac/)

Consider a simulated model with only two permissions:

```text
Role Observe:
  - read data needed for on-call operations

Role Configure:
  - edit monitor configuration

User Minh has Observe + Configure:
  - receives permissions granted by both roles
```

If you want Minh to only observe, adding a role named "Limited" while keeping Configure does not prove edit permission was revoked. You must identify every place granting edit permission and adjust assignments or permissions accordingly.

| Change | What Must Be Evaluated |
| --- | --- |
| Adding a new role | Does it open additional permissions beyond the need? |
| Removing a permission from one role | Does another role re-grant that permission? |
| Editing a shared role | Which users all receive the change? |
| Assigning roles via identity groups | Which mappings will continue reassigning the role? |
| Changing work teams | Are old permissions still needed? |
| Granting temporary access | Who revokes it and based on what milestone? |

Role names are labels for human management. A role named "Read Only Checkout" is meaningful only when actual permissions and data restrictions match that name.

Similarly, a team is an organizational unit. Distinguish filtering asset display by team from access control policies. Datadog documentation notes Personalized Team Views are a display filter, whereas access control mechanisms determine permissions. [Teams and access](https://docs.datadoghq.com/account_management/guide/teams-and-access/)

## 4. List Actions by Job Function

Some permissions to recognize:

| Need | Example Permission Identifier |
| --- | --- |
| Read APM | `apm_read` |
| Read logs data | `logs_read_data` |
| View RUM application data | `rum_apps_read` |
| View Session Replay | `rum_session_replay_read` |
| Read dashboards | `dashboards_read` |
| Read monitors | `monitors_read` |
| Manage user access | `user_access_manage` |

The permissions catalog may include Preview statuses or special default permissions; read descriptions and current enforcement status when creating roles, especially platform permissions related to metrics. [Datadog Role Permissions](https://docs.datadoghq.com/account_management/rbac/permissions/)

Start from job duties rather than starting from a broad role:

```text
Job: Checkout on-call during business hours.
Needs:
- Identify errors and latency.
- View checkout logs and traces.
- View shared operational dashboards.
- Update checkout monitors if assigned.

No identified need:
- Edit organization permissions.
- Manage other people's keys.
- Read payment business data.
- View Session Replay of unrelated applications.
```

Then record each action in a table:

| Action | Data or Resource Type | Expected Scope | Approver |
| --- | --- | --- | --- |
| View failing requests | APM traces | Checkout production | Service owner |
| Search exception logs | Logs | Checkout production | Data owner |
| View latency | Metrics | Agreed operational metrics | Platform owner |
| Adjust threshold | Monitor | Checkout monitors | Monitor owner |
| View end-user details | RUM or replay | Only when specifically tasked | Application owner |

The job table is not an API configuration. It is input for administrators to choose available permissions, resource policies, and data policies. Explicitly note requirements not yet supported by the product rather than assuming a single tag will solve everything.

## 5. Choose a Telemetry Restriction Model

You can block an entire data type by not granting the corresponding read permission; when splitting within a data type is needed, use telemetry restrictions by business scope. Datadog guides classifying needs by data type, source service, or sensitivity tier. [Protecting Sensitive Data](https://docs.datadoghq.com/getting_started/access_for_enterprises/protecting_sensitive_data/)

A **Restricted Dataset** defines a telemetry scope and the groups allowed access. In **Organization Settings > Access Control**, select **New Policy**, choose product, tags, and recipients, then save. Each telemetry type uses one tag key or attribute for its dataset strategy. [Data Access Control](https://docs.datadoghq.com/account_management/rbac/data_access/)

Distinguish the two modes for data outside datasets:

| Mode | Meaning |
| --- | --- |
| Unrestricted | Data outside datasets, including data without matching tags, can still be viewed by users with appropriate permissions |
| Restricted | Data outside datasets is hidden by default; appropriate grants are needed to view it |

This choice alters how unclassified data is handled. Assess coverage before switching to Restricted. [How to choose data mode](https://docs.datadoghq.com/getting_started/access_for_enterprises/protecting_sensitive_data/)

In addition, **unrestricted access** by telemetry type allows designated groups to bypass dataset boundaries for that type; permissions and Logs Restriction Queries may still apply. [Unrestricted User Groups](https://docs.datadoghq.com/account_management/rbac/data_access/)

In practice, record separately:

```text
Product: Logs
Tag key used for data boundary: access_domain
Values to separate: checkout, payment, platform
Mode for data outside datasets: must be explicitly decided
Groups with unrestricted access: must be explicitly listed
Who can change membership or policies: must be identified
```

`access_domain` is an example tag name created for this lesson. It is not a special field that automatically creates permissions in Datadog. Having tags without an applied policy does not establish an access restriction.

## 6. Capability Matrix by Product

Within the scope of this lesson, Data Access Control documentation currently lists:

| Telemetry | Restricted Dataset |
| --- | --- |
| Logs | Supported |
| APM traces | Supported |
| Custom metrics | Supported |
| Standard metrics | Not supported by this mechanism |
| RUM sessions | Supported |
| Database Monitoring, hosts, processes, containers, serverless | Preview upon request |

This reflects the capability of the dataset mechanism, not every permission of each product. [Supported telemetry types](https://docs.datadoghq.com/account_management/rbac/data_access/)

When designing, create an additional organizational checklist:

| Product in Use | Must Be Confirmed Before Acceptance |
| --- | --- |
| Logs | Data mechanism in use, legacy index permissions if still present, Live Tail, archive |
| APM | Specific traces, service entry, related data generated elsewhere |
| Metrics | Which category the metric belongs to; whether restricted series carry the boundary tag |
| RUM | Session data, replay permissions, and collection settings |
| Dashboard | Resource permissions, widget data, sharing methods |
| Monitor | Creator or editor, query scope, content sent to recipients |
| API or automation | Execution identity, permissions, scopes, and output export path |

Support status can change. A "Preview" row in documentation does not mean your organization has the feature enabled, and succeeding on one product does not confirm the remaining products.

## 7. Logs: Restriction Queries, Indexes, and Configuration Permissions

Logs has `logs_read_data` and the restriction query mechanism. Log access from multiple roles is additive across granted datasets; a role can have at most one restriction query attached. Legacy index permissions can further restrict indexed data. Reading archives, searching archives, or rehydrating are separate permissions to inspect when using archived data. [Logs RBAC Permissions](https://docs.datadoghq.com/logs/guide/logs-rbac-permissions/)

Simulated example of how they combine:

```text
Role CheckoutLogs:
  can read logs, restriction query = service:checkout-api

Role ProdLogs:
  can read logs, restriction query = env:prod

User with both roles:
  can receive logs matching checkout-api OR logs matching prod,
  under the relevant system access conditions.
```

To restrict simultaneously to checkout and production in this model, you must express the desired condition in an appropriate query and confirm no other role grants broader access. Do not treat two roles as two conditions that must both be true together.

Restriction queries apply when querying logs, including Log Explorer, Live Tail, rehydration, and log widgets; API documentation lists supported components including reserved attributes, messages, and tags. [Logs Restriction Queries API](https://docs.datadoghq.com/api/latest/logs-restriction-queries/)

Datasets and restriction queries are two distinct mechanisms; when both are used, both restrictions apply. Datadog recommends choosing one solution to restrict logs. [Logs and Data Access Control](https://docs.datadoghq.com/account_management/rbac/data_access/)

For environments with existing legacy configuration, do not immediately delete index permissions or restriction queries. First document current effects, user groups, and access paths. Then select the target strategy and verify results before removing old mechanisms.

Permission to edit pipelines or indexes can alter data paths, retention, or processing capability. Therefore, reading logs for on-call operations does not automatically imply needing to manage all log configurations.

## 8. APM and Metrics: Follow the Same Information Across Multiple Storage Places

Suppose a checkout request produces three outputs:

```text
Request
  ├─ Trace: resource, error, timing, and span attributes
  ├─ Log: exception message with trace ID
  └─ Custom metric: error count by service and access_domain
```

In practical design, establish three corresponding protection rows. A policy on traces does not prove related logs or metrics are properly restricted. The fact that they describe the same request only helps correlate investigations—it does not replace access configuration at each store.

Simulated requirement example:

| Data | What the Checkout Team Needs | What Must Be Checked Separately |
| --- | --- | --- |
| Checkout traces | Read to find slow segments | Are spans or attributes outside expected scope visible? |
| Checkout logs | Read exceptions and request context | Do they contain sensitive fields unnecessary for on-call? |
| Checkout error custom metric | View error counts and rates | Do series carry the tag used as a boundary? |
| Shared infrastructure metrics | View agreed shared health | Are metric type and restriction capability aligned with needs? |

For APM, read permissions and permissions to edit ingestion or retention must be checked separately in the permissions catalog. For example, `apm_retention_filter_write` allows creating, editing, and deleting retention filters. [APM permissions](https://docs.datadoghq.com/account_management/rbac/permissions/)

Do not use sampling or retention to simulate access control. If a trace is no longer kept, no one can find that trace; this is different from only one group being permitted to read it. When troubleshooting access, distinguish "data does not exist in the queried source" from "data exists, but this identity is not permitted to see it."

In the exercise, if the requirement is "hide all payment-related data from non-payment groups," the product table in the previous section shows you must clarify the scope of "all." Lock down metric types, traces, logs, and derived resources; note uncovered parts instead of claiming one policy covers everything.

Reducing sensitive data at collection time is also a separate layer. Datadog allows configuring the SDK or Agent to process trace data before sending, and provides mechanisms at ingestion. [APM Data Security](https://docs.datadoghq.com/tracing/configure_data_security/)

Read permissions decide who sees remaining data. Collection and sanitization decide what information enters the system. The two require separate owners and checks.

## 9. RUM and Session Replay: Separate Viewing Permissions from Collection Choices

Datadog provides functional RUM permissions, including a separate permission to view Session Replay. RUM documentation also describes collection and privacy protection options; Session Replay masking occurs on the device and masked portions cannot be recovered for viewing. [RUM Data Security](https://docs.datadoghq.com/data_security/real_user_monitoring/)

Accordingly, when designing access, record three distinct rows:

| Decision | Practical Question |
| --- | --- |
| Collection | Is collecting this interaction or user attribute necessary? |
| Session scope | Which team needs to view data for which application? |
| Replay | Who has tasks requiring opening session recordings? |

For example, an engineer needing to inspect JavaScript errors may not need to watch replays for every application. A support team needing to view one session for a support case may not need to edit RUM application settings.

A test should use mock data:

```text
Account A: tasked with reading RUM, not granted replay viewing.
Account B: tasked with reading RUM and replay within assigned scope.

Checks:
- Do both accounts access the expected application?
- Is A blocked from opening replay by actual permissions?
- Can B open an authorized mock replay?
- What happens when navigating directly to an out-of-scope session URL?
- Do permitted attributes still contain unnecessary data?
```

Do not record an expected result as a verified result. Only mark pass after actually testing on an organization with the corresponding configuration.

During an incident, someone unable to view replay can still proceed using metrics, frontend errors, or permitted traces. Investigation records should note observation limits so recipients understand why a source was not used.

## 10. Dashboards and Notebooks: Resource Permissions Differ from Data Content

Granular Access Control allows restricting certain resources by role, team, user, or supported identity. Someone with `user_access_manage` can elevate access on eligible resources; therefore, you must know the administrative path alongside direct grant lists. [Granular Access Control](https://docs.datadoghq.com/account_management/rbac/granular_access/)

For dashboards, edit permissions can be set under **Configure > Permissions**. Current documentation notes that per-dashboard View restrictions must be requested to be enabled for paid plans. Restricting editing alone does not restrict viewers. [Dashboard permissions](https://docs.datadoghq.com/dashboards/configure/#permissions)

In a simulated design:

```text
Dashboard checkout-operations:
- CheckoutMaintainers group: needs edit.
- Observers group: needs view.
- Data inside each widget: must be checked under viewer identities.
```

If you want a group to see only aggregate numbers, design content and permissions for that exact need. Do not put a detailed log table into a dashboard and assume a "Viewer" permission turns the table into less sensitive information.

Elements to check when sharing a resource:

| Component | Question |
| --- | --- |
| Name and description | Is sensitive info written directly? |
| Widget query | Which telemetry type and scope does it read? |
| Static content | Are log snippets, tokens, or customer data pasted in? |
| Investigation links | Do recipients need and have permission to open target sources? |
| Exports or images | Where will copies be stored and shared? |
| Edit permissions | Who can change queries or add new widgets? |

Text or image copies exported outside the system have their own lifecycle. Changing a role later does not automatically revoke downloaded or sent copies.

A Shared Dashboard is a separate access path: viewers see data displayed under the creator's permissions. Content must be reviewed before sharing. [Shared Dashboards](https://docs.datadoghq.com/dashboards/sharing/shared_dashboards/)

Therefore, the practice exercise does not require creating a public link. Simply list existing sharing forms, owners, and recipient scopes to evaluate boundaries accurately.

## 11. Monitors: Check Both the Query and Outbound Information

Data Access Control documentation notes that monitors run as a system user with full data access, differing from a user's direct queries. Thus, creating monitors that read sensitive data must be controlled. [Monitor-related restrictions](https://docs.datadoghq.com/account_management/rbac/data_access/#monitors)

Simulated example: someone who cannot read payment logs directly might propose a monitor counting payment errors and sending results to a broad channel. Even as a count, it may reveal information the organization wants restricted. Monitors must be evaluated as both result generators and distributors.

Review template:

```text
Monitor: payment-sensitive-error-count
Owner: payment team
Query: mock data with access_domain:payment
Allowed creators/editors: assigned management group
Result recipients: verified response channel
Message content: sufficient for triage, avoiding detailed business data
Items to check: query, group-by, data samples, title, and target links
```

Grouping by a sensitive value can put that value into group names or notifications. Therefore, inspect result content, template variables, and destinations—not only who can open the monitor page.

When creating monitors for shared systems, you may need to separate high-level alerts for platform teams from detailed alerts for data owners. That is a content and recipient design choice. Final results still need verification with mock data before going into operation.

Beyond changing thresholds, consider permissions for muting, resolving, editing notifications, or changing query scope. These operations carry different operational impacts; needing to receive alerts does not imply needing to edit all configurations.

## 12. APIs, Service Accounts, and Scopes

Application keys are tied to an owning identity; scopes narrow which operations a key can invoke. A key cannot grant permissions its owner does not have. Documentation currently recommends PATs or SATs for new integrations, including AI agents and MCP clients, instead of application keys. [API and Application Keys](https://docs.datadoghq.com/account_management/api-app-keys/)

Service Access Tokens belong to service accounts, require scopes, and can have configurable expiration. API activity is attributed to the owning service account rather than an individual person. [Service Access Tokens](https://docs.datadoghq.com/account_management/service-access-tokens/)

When building an automation matrix, record the execution identity rather than the script author's name:

| Item | Simulated Example |
| --- | --- |
| Task | Read checkout monitor status |
| Identity | Service account checkout-reporting |
| Required permissions | Only read operations serving reporting |
| Scopes | The APIs actually used |
| Resource scope | Assigned monitors or resources |
| Output | Report without out-of-scope data |
| Lifecycle | Owner, expiration, revocation method |
| Testing | Permitted and out-of-scope cases |

Do not infer from a successful UI action that automation definitely holds the same permissions. It may use a different account, token, scope, or organization.

Conversely, if automation uses credentials of a broadly privileged account, the script currently containing a narrow query does not prove the credential is restricted. The query is the program's current behavior; scopes and policies are what limit what that identity can request.

Do not put real secrets into exercises, screenshots, or permission tickets. Audit ledgers only need credential type, management ID, owner, and scopes, not secret values.

## 13. Boundary Tags Must Be Managed as Part of Design

A tag-based policy depends on data matching that tag. If a team renames a service, a pipeline drops attributes, or a new source omits the tag, the actual scope can diverge from expectations.

Use a self-authored table to govern tags:

| Element | Example in Simulated Organization |
| --- | --- |
| Canonical key | `access_domain` |
| Valid values | `checkout`, `payment`, `platform` |
| Value decision owner | Service owners and platform team |
| Assignment point | Confirmed instrumentation or pipeline |
| Inspection source | Sample logs, spans, and metric series |
| Missing tag handling | Must have explicit decision per data mode |
| Rename handling | Planned updates to data, policies, and tests |
| Who can modify | Teams permitted to change relevant configurations |

Data having `service:checkout-api` does not mean it already has `access_domain:checkout`. There is no automatic relationship between two keys simply because humans see them as related.

Cases to check:

```text
Record L1: service=checkout-api, access_domain=checkout
Record L2: service=checkout-api, missing access_domain
Record L3: service=payment-api, access_domain=checkout
Record L4: service=payment-api, access_domain=payment
```

L2 tests unclassified data. L3 tests misclassification. A policy can behave accurately according to tags yet still violate business intent if input tags are wrong. Therefore, verifying tag mapping is part of acceptance, not merely confirming the Save button worked.

Boundary tags should have stable, easily verifiable values. Avoid using personal information as values solely to create boundaries. In metrics, adding granular values must also be evaluated alongside series design and collection costs.

## 14. Design Scenario: Checkout, Payment, and Shared Platform

Suppose an organization has three teams. The goal is to support rapid investigation while limiting information by duty.

| Team | Duty | Primary Need |
| --- | --- | --- |
| Checkout | Operate checkout-api | Checkout logs and traces; edit assigned checkout resources |
| Payment | Operate payment-api | Payment logs and traces; view team's related data |
| Platform | Operate shared infrastructure | Agreed shared health metrics, platform incident handling |
| Contractor | Assist building dashboards | Only selected resources and data for the job |

Do not infer from Platform's duty that the team automatically needs all payment business data. If broad permissions are needed for emergency response, document that as a separate request with an approver and usage procedure.

A proposed design can be described in YAML for discussion:

```yaml
# Requirement model authored by this lesson.
# Not a Datadog API or Terraform schema.
access_plan:
  checkout_engineer:
    capabilities:
      - investigate_checkout
      - edit_assigned_checkout_monitors
    telemetry:
      logs_domain: checkout
      apm_domain: checkout
      custom_metrics_domain: checkout
    assets:
      checkout_dashboard: edit
      platform_overview: view

  payment_engineer:
    capabilities:
      - investigate_payment
    telemetry:
      logs_domain: payment
      apm_domain: payment
      custom_metrics_domain: payment

  contractor:
    capabilities:
      - view_selected_operational_summary
    telemetry:
      raw_logs: not_required
      raw_traces: not_required
      session_replay: not_required
    assets:
      contractor_summary: view
```

This template avoids putting real credentials or IDs in the lesson. During implementation, each line must be translated into product-supported mechanisms and re-verified.

Create a supplementary decision table:

| Question | Decision to Finalize |
| --- | --- |
| How is data without `access_domain` handled? | Mode and where missing tags are detected |
| What permissions does someone in both Checkout and Payment receive? | Merged permissions across actual assignments |
| Does the Contractor need to edit dashboards? | If yes, specify exact resources and allowed content types |
| In which incidents does Platform need to see business logs? | Duty, grantor, and logging method |
| Which resources already have share links? | Recipients, content, and link lifecycle |
| How are unenabled Preview products handled? | Remaining limitations and suitable separation options |

An option that cannot satisfy every requirement can still be clearly described. Unsupported portions must appear in implementation decisions to avoid creating expectations of absolute isolation.

## 15. Acceptance via Permitted and Restricted Cases

To evaluate a policy, you need mock data known to exist and test identities with exact expected assignments. An empty query does not prove a policy is working: the query might be wrong, the time range wrong, or data not yet ingested.

Simulated dataset:

| ID | Type | `access_domain` | Purpose |
| --- | --- | --- | --- |
| L-C | Log | checkout | Permitted case for checkout |
| L-P | Log | payment | Out-of-scope case for checkout |
| L-U | Log | Missing | Test unclassified data |
| T-C | Trace | checkout | Open permitted specific trace |
| T-P | Trace | payment | Directly open out-of-scope object |
| M-C | Custom metric series | checkout | Test metric queries on supported type |
| R-C | Mock RUM session | Per agreed app mapping | Test RUM and replay separately |

For each case, record expected before observing actual:

| Test Identity | Action | Expected | Actual |
| --- | --- | --- | --- |
| CheckoutOnly | Search L-C | Viewable | Not tested |
| CheckoutOnly | Search L-P or open direct link | Must not see out-of-scope data | Not tested |
| CheckoutOnly | Search L-U | Per unclassified data decision | Not tested |
| CheckoutOnly | Open T-C | Viewable within scope | Not tested |
| CheckoutOnly | Open T-P | Per configured APM restriction | Not tested |
| CheckoutOnly | Edit payment monitor | Cannot edit if unassigned | Not tested |
| CheckoutAndPayment | Search both teams' data | Per designed merged permissions | Not tested |
| Contractor | Open raw logs | No granted need | Not tested |

"Not tested" is intentional in the example. The lesson does not claim these checks were executed on a real account.

A passing check should record:

```text
Identity:
Organization and timestamp:
All relevant roles and memberships:
Product / access path:
Policy or resource under evaluation:
Mock data known to exist:
Expected result:
Observed result:
Minimal evidence:
Verifier:
```

Use an admin account to confirm mock data exists and inspect configuration, then switch to the test identity. Do not use an admin's ability to see data to conclude restricted users have the right experience.

## 16. Check Related Access Paths

A data restriction must be evaluated across paths actually used in work: explorers, direct links, widgets, APIs, and reports. The test suite need not exercise every Datadog feature, but it must cover paths the organization operates.

| Path | What to Check |
| --- | --- |
| Explorer | Broad queries and queries targeting permitted data |
| Direct link | Must not rely merely on hiding list views |
| Dashboard or notebook | Widgets and static content |
| API | Identity, scopes, returned data |
| Monitor | Query scope and output sent to recipients |
| Sharing or export | Recipients and copy content |
| AI tools | Execution identity and where results are displayed |

With Datadog MCP Server, MCP channel permissions are evaluated alongside roles, scopes, resources, and data restrictions. MCP does not grant permissions beyond the calling identity's Datadog permissions. [Access Control for MCP](https://docs.datadoghq.com/account_management/rbac/mcp_access/)

In the exercise, if a chatbot uses a service account's credentials, you must evaluate that service account's permissions. Do not look only at the role of the person opening the chat window.

An analysis scenario:

```text
Service account A is permitted to read payment data.
User B is not permitted to read payment directly.
An app uses A to answer B's questions.

Design questions:
- How does the app identify who B is?
- Are app users and response contents controlled?
- Where is data stored or forwarded?
- Who is accountable for A's permissions?
```

This scenario illustrates needing to inspect both data sources and outputs. Do not assume all AI tools use the same identity or permission model.

For AI products with their own data, read their specific restrictions as well. For example, Agent Observability distinguishes restrictions by project and application; some cases have specific limits for spans, annotation queues, and managed prompts. [Agent Observability access control](https://docs.datadoghq.com/llm_observability/data_governance/access_control/)

This lesson does not expand into configuring those products. The key takeaway is: read permissions of an app or agent must be evaluated at the execution identity and where results are delivered.

## 17. Reversible Step-by-Step Permission Changes

Changing a shared role can affect many people. Changing a data mode can make sources disappear from an on-call team's screen. Before applying, prepare an impact scope and a concrete rollback path.

Suggested procedure for a practice environment:

1. Finalize the access requirement in job terms.
2. Record current configurations of relevant roles, resources, and data policies.
3. Confirm mock data and test identities.
4. Prepare a small, targeted change.
5. Test both permitted and out-of-scope cases.
6. Confirm required investigation tasks still succeed.
7. Record results and remaining limitations.
8. Expand scope after accountable owners accept results.

Change template:

```text
Goal:
Checkout engineers can read checkout logs, cannot see payment logs.

Current state:
Must list all relevant roles, restriction queries, and datasets.

Planned change:
Per the logs mechanism chosen by the organization.

Test accounts:
CheckoutOnly, CheckoutAndPayment, and admin verifying data.

Tasks to preserve:
Investigate checkout errors, open assigned traces and dashboards.

Rollback condition:
If checkout on-call tasks lose permissions outside design,
restore recorded configuration and analyze root cause.

Completion evidence:
Test results with assignments and timestamp.
```

Do not use "the Save button succeeded" as the sole acceptance criterion. It shows configuration was saved, not that effective permissions match intent.

When temporary permissions are needed during an incident, records should include reason, scope, accountable person, and revocation or review time. After the incident, verify temporary access no longer remains via another role, membership, or automation-held credential.

## 18. Diagnose When Users See Different Results

Two engineers opening the same screen can see different results due to identity, data, and query scope. Ordered diagnosis avoids expanding permissions just to make errors disappear.

| Symptom | Possibilities to Check |
| --- | --- |
| No logs visible | Time range, query, ingestion, role, restriction query, dataset, index |
| Sees checkout but not payment | May be working per policy; check requirements first |
| Explorer has data but widget is empty | Widget query, time range, data source, and identity |
| UI works but API fails | Token owner, scopes, site, organization, and resource |
| User sees broader scope than expected | Another role, another membership, unrestricted access, wrong tag |
| Cannot edit dashboard | Functional permissions and resource permissions |
| Data still appears in notifications | Check monitors and outbound content |
| Removed access yet automation still runs | Automation may use another identity |

A practical sequence:

```text
1. Identify exact user or service account.
2. Confirm organization and site.
3. List actual roles and memberships.
4. Check permission for the action.
5. Check resource permissions.
6. Confirm mock data exists and carries the right tags.
7. Check product policy and data mode.
8. Check scopes or controls of the calling channel.
9. Record root cause, minimal change, and re-test result.
```

Avoid resolving issues by assigning Admin role to the affected account. Doing so may make the action succeed without identifying the exact missing permission layer, while altering access scope far beyond the need.

If the root cause is data missing a tag, adding broad permissions can mask a classification bug. If the root cause is uncollected data, increasing permissions will not regenerate data. Fix the exact layer causing the issue.

Permission and configuration changes must be logged. Datadog notes Audit Trail as the source for tracking changes such as role assignments, permissions, and access settings. [Governance and auditing](https://docs.datadoghq.com/getting_started/access_for_enterprises/creating_access_policies/#governance-and-auditing)

## 19. Practice Exercises and Self-Check Questions

### Exercise 1: Find Broader-Than-Expected Grants

A user has two roles:

```text
CheckoutReader: logs_read_data with restriction checkout.
ProductionReader: logs_read_data with restriction production.
```

The business requirement is to view only checkout production. Explain why two roles cannot be treated as two filters that must both match. Propose how to write a target condition and which assignments must be checked.

Deliverable: desired scope, scope potentially granted by each role, mock data for checkout staging and payment production, plus expected results for each case.

### Exercise 2: Detect Unprotected Data Portions

A team restricted payment traces, yet still has logs containing the same request context, custom metrics by business group, and an externally shared dashboard.

Build a table of data sources, access identities, where data appears, and mechanisms to check. Do not claim everything is safe just because the original trace is restricted.

### Exercise 3: Evaluate Missing-Tag Data

Use L1–L4 from section 13. Determine expected results for each record under the organization's strategy. Document missing tags separately from wrong tags. Explain why both must be tested.

### Exercise 4: Review API Requirements

An automation only needs to read checkout monitors but currently uses credentials from an account with administrative permissions. Write a change request including target identity, required actions, scopes, resources, owner, and out-of-scope checks.

Do not create real credentials to complete the exercise. The goal is to describe required permissions and demonstrate a sufficiently concrete verification plan.

### Self-Check Questions

| Question | Answer Guidance |
| --- | --- |
| Does adding a narrow role revoke permissions from a broad role? | Must inspect all granted permissions; roles are additive |
| Is a dashboard with a team filter already a data policy? | Display filters do not prove enforcement |
| Does replay view permission imply ability to edit RUM apps? | These are actions requiring separate permissions |
| Does failing to find a trace prove an access block? | Must rule out time range, query, collection, and retention |
| Do custom metric restrictions apply to all metrics? | Check metric type and supported mechanisms |
| Does restricting editors alone hide a dashboard? | Edit permissions and view permissions must be evaluated separately |
| Do notification recipients always share the creator's permissions? | Must inspect content and distribution path |
| Does a script using a narrow query mean the token is narrow? | Must verify identity permissions and actual scopes |
| When renaming a service, what must be reviewed? | Data, mappings, policies, resources, and verification tests |

A completed lesson record must include at least one permitted case, one out-of-scope case, one missing-tag case, and one access path via API or widget. Results must separate expected from actual; untested parts retain unconfirmed status.

## 20. Reference Documentation and Outputs to Retain

Official sources to verify current configurations:

- [Access Control](https://docs.datadoghq.com/account_management/rbac/): roles, custom roles, and additive permissions.
- [Datadog Role Permissions](https://docs.datadoghq.com/account_management/rbac/permissions/): permission names and enforcement statuses.
- [Creating Access Policies](https://docs.datadoghq.com/getting_started/access_for_enterprises/creating_access_policies/): selecting and combining mechanisms.
- [Data Access Control](https://docs.datadoghq.com/account_management/rbac/data_access/): datasets, supported telemetry, and limitations.
- [Protecting Sensitive Data](https://docs.datadoghq.com/getting_started/access_for_enterprises/protecting_sensitive_data/): choosing a data restriction model.
- [Logs RBAC Permissions](https://docs.datadoghq.com/logs/guide/logs-rbac-permissions/): logs permissions and legacy configurations.
- [Granular Access Control](https://docs.datadoghq.com/account_management/rbac/granular_access/): restricting individual resources.
- [Shared Dashboards](https://docs.datadoghq.com/dashboards/sharing/shared_dashboards/): data sharing paths.
- [API and Application Keys](https://docs.datadoghq.com/account_management/api-app-keys/): identities and scopes.
- [Service Access Tokens](https://docs.datadoghq.com/account_management/service-access-tokens/): automation via service accounts.
- [Access Control for MCP](https://docs.datadoghq.com/account_management/rbac/mcp_access/): permission layers when calling via MCP.

Save the job matrix, actual assignments, applied policies, mock-data test results, and remaining product-level limitations. That record helps on-call staff understand their observation scope and helps administrators adjust permissions without breaking necessary investigation capabilities.
