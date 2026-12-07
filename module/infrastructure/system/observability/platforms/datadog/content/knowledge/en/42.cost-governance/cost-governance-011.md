# Evaluating Availability, Plan Entitlements, and Current Documentation Before Deployment

A demo shows how conveniently RUM links to traces, error sessions stay retained, and an investigation dashboard opens right up. Moving that same design into a real environment, deployment teams can hit different realities: the target site lacks a partial feature, the organization has not enabled the capability, the account is on a trial, an older SDK lacks parameters, or automation identities lack required permissions.

Pre-deployment evaluation turns "Datadog has this feature" into a concrete statement: **the capability works in the target organization, on the target platform and version, under understood plan entitlements and costs, and was proven by an appropriate test**. That conclusion needs evidence so operators can re-verify later.

This lesson outlines an evaluation workflow for infrastructure and application observability using metrics, logs, APM, dashboards, and alerts. Service names and scenario result tables are hypothetical; they do not confirm entitlements, pricing, or configurations of any specific Datadog account.

## 1. Availability comprises multiple independent conditions

Seeing a button in the UI does not prove a feature is production-ready. Conversely, one person not seeing a button does not prove the product lacks that feature.

| Dimension to evaluate | Question to answer | Appropriate evidence |
| --- | --- | --- |
| Product | Which capability solves the observability requirement? | Product docs and business scenario |
| Site | Is the capability available on the site receiving data? | Site-selected docs and applicability confirmation |
| Organization | Is the feature enabled in the target org? | Org settings, activation status, test run |
| Plan entitlements | Which plan, add-on, trial, or agreement permits usage? | Plan & Usage, contract details, account confirmation |
| Permissions | Can humans and automation identities run needed actions? | Roles, scopes, resource permissions, and test runs |
| Technical | Are Agent, SDK, runtime, OS, and networking compatible? | Compatibility matrix, release notes, test output |
| Data | Is required data sent, tagged, and retained for queries? | Telemetry samples, queries, sampling and retention config |
| Operations | Are there owners, usage tracking, and rollback paths? | Change record, baseline, and test results |

This is an internal evaluation framework proposed by the lesson. Each dimension needs its own conclusion; never collapse everything into one checkbox reading "Datadog supported: Yes."

For example, APM receiving traces does not automatically prove an associated profiling or debugging feature works too. The same tracer may support sending traces while failing prerequisites for an add-on capability the team wants to use.

### 1.1. Separate "supported in principle" from "proven working"

Evidence levels can be broken into three steps:

1. **Documented support:** documentation describes the feature in a fitting context.
2. **Confirmed account and technical prerequisites:** site, org, plan, permissions, and versions verified.
3. **Tested the actual scenario:** data traverses the intended path and operators complete required actions.

An option reaching only step 1 still has work ahead. A test succeeding under an administrator account has not finished step 3 if production will run under a CI identity with different permissions.

## 2. Start from the observability outcome required

Before picking plans or enabling extra products, state requirements as testable behavior:

> When `checkout-api` latency spikes, on-call must isolate slow request groups, open a representative trace, inspect related logs, and identify the running deployment version.

This requirement is more specific than "enable full APM." It lets you evaluate each required link:

```mermaid
flowchart LR
    A[Detect rising latency] --> B[Identify service and environment]
    B --> C[Find representative trace]
    C --> D[Read related logs]
    D --> E[Check deployed version]
    E --> F[Form evidence-backed hypothesis]
```

From there, the deployment team can build a table:

| Requirement | Mandatory or optional | What must be proven |
| --- | --- | --- |
| Latency metrics by service and env | Mandatory | Series exist with exact scope and unit |
| Traces of slow requests | Mandatory | Suitable samples found in investigation window |
| Logs linked to traces | Mandatory | Correlation fields exist and data is queryable |
| Deployed version | Mandatory | Version tag displays consistently |
| User replay | Optional in this scenario | Needed only if explaining frontend errors |
| A new widget in Preview | Optional in this scenario | Alternate query view exists if not enabled |

Mandatory tiers in the table belong to the hypothetical scenario. For a frontend-focused system, replay might be more critical. Decisions must follow the system's investigative goals, not feature novelty.

### 2.1. Identify functional alternatives

If a widget is unavailable, an alternate query or dashboard works as long as it answers the same question. If traces are never collected, swapping widgets will not fix missing data.

Alternatives must state what is preserved and what is lost. For example, "using logs to look up request ID" aids investigation, yet does not match flame graphs or span relationships. Never call two options equivalent without testing the same scenario.

## 3. Confirm target site and organization

Datadog operates multiple independent sites; data is not automatically shared across sites. Documentation also provides a site selector because features can vary by site. [Getting Started with Datadog Sites](https://docs.datadoghq.com/getting_started/site/).

Therefore, before copying configs, record explicitly:

- Site of the organization receiving data.
- Active organization and which org owns which environment.
- Endpoints for each ingestion or query path.
- Site selected on the documentation page being read.

Someone with access to multiple organizations can easily open a dashboard in one org and then create API credentials or deploy Agents for another org. Identical service names do not prove you are viewing the same dataset.

### 3.1. Distinguish site parameter, web app URL, and API URL

Illustrative example for EU1:

| Value type | Example |
| --- | --- |
| Web app URL | `https://app.datadoghq.eu` |
| Site parameter | `datadoghq.eu` |
| API URL in matching config | `https://api.datadoghq.eu/` |

The first two appear in the [Datadog Sites table](https://docs.datadoghq.com/getting_started/site/). API URL is tool-specific configuration; for instance, the Datadog Terraform provider documents `api_url` for EU without appending `/api/` as the base URL. [Datadog Terraform Provider Docs](https://raw.githubusercontent.com/DataDog/terraform-provider-datadog/master/docs/index.md).

Never paste browser URLs into every endpoint field. Each Agent, SDK, API client, or provider requires values specified in its own documentation.

An Agent snippet illustrating only site and identifiers:

```yaml
site: datadoghq.eu
tags:
  - env:staging
  - service:checkout-api
  - version:release-candidate
```

This is a configuration snippet, not a complete installation config. When applying, keep endpoints and credentials aligned to the target organization; take remaining fields from guides matching your deployment method.

### 3.2. Never infer permissions across organizations

User permissions in a parent organization must not be assumed identical in child organizations. Datadog notes roles are not shared between parent and child organizations. [Access Control Documentation](https://docs.datadoghq.com/account_management/rbac/).

Test with the exact identity and org used in operations. If a dashboard or API only works after switching to an admin's org, the evaluation record does not prove production readiness.

## 4. Check plan entitlements and how usage accrues

A general plan name does not fully answer whether a capability is usable. Confirm the product, add-ons if any, billing dimensions, and account-specific terms.

Datadog's [Pricing page](https://www.datadoghq.com/pricing/) is a public reference by product. For deployment decisions, verify against account details and applicable agreements instead of applying public examples or entitlements across every organization.

### 4.1. Ask questions per specific capability

| Capability planned | Plan and usage questions |
| --- | --- |
| Infrastructure collection | Which resources are metered under the chosen product? |
| Logs | Which ingestion, indexing, retention, or extra capabilities accrue? |
| APM | How are trace ingestion, indexed spans, and add-ons metered? |
| Custom metrics | Which usage model does the account use; what must be tracked? |
| RUM and Replay | Which models govern session ingestion, retention, and replay? |
| Synthetic tests | Which test types, schedules, matrices, and usage dimensions apply? |

This table is a verification checklist, not a description of a specific plan's entitlements. Fill answers from the target product and account.

For example, documentation includes Metric Name pricing for custom metrics in opted-in organizations; this model relies on metric names and datapoints, excluding cardinality-based Timeseries SKUs. [Metric Name Pricing Documentation](https://docs.datadoghq.com/account_management/billing/metric_name_pricing/).

Consequently, a forecast using only timeseries counts may misrepresent an account's model. Before deployment, confirm units first and build measurements and forecasts accordingly.

### 4.2. Distinguish trials from long-term entitlements

Plan & Usage displays plan info and self-service trial management where supported by the account. Trials have end dates; documentation notes post-trial usage may incur charges. [Plan & Usage Documentation](https://docs.datadoghq.com/account_management/plan_and_usage/).

A successful trial test proves technical capability under trial conditions. It does not prove the team has an approved path after expiration.

In evaluation records, track separately:

```text
Feature tested: Yes / No
Entitlement status: Trial / Confirmed / Needs verification
Trial end date if any:
Conditions to continue using:
Owner reviewing usage and deciding before deadline:
```

If continuation terms remain unclear, limit testing and track usage within a bounded scope; avoid committing long-term operations to full reliance on that feature yet.

### 4.3. Forecast usage volume before monetary estimates

Estimate hosts, log bytes, spans, sessions, or test executions per deployment scope. Prepare a baseline alongside scale-up scenarios. State assumptions for sampling, retention, runtime hours, and emitter counts.

Then reconcile usage against the account's calculation model. If unit prices or allotments remain unconfirmed, keep financial columns marked pending verification while completing technical measurements. Never present an ungrounded estimate as committed cost.

## 5. Read release status per exact feature

Datadog uses the Preview label for early access prior to general availability; features remain under development and may be incomplete. [Datadog Preview Definition](https://docs.datadoghq.com/glossary/#preview).

Never infer whole-product status from one component. A widely adopted product can still contain a new widget, API, or processing mode in limited access.

| Status encountered in docs | What to verify before deployment |
| --- | --- |
| General Availability or general support | Site, plan, versions, and specific limits must still fit |
| Preview or Beta | Opt-in terms, org enablement, scope, expected changes, and fallbacks |
| Limited Availability or phased rollout | Whether target org is enabled or waiting; which scopes are active |
| Deprecated or migration guide | Replacement config, deadlines if any, and migrating data or assets |
| Examples shown on only one platform tab | Whether examples apply to your runtime and install method |

This table guides questioning; actual terms come from each feature's documentation page. Never assume support SLAs or rollout dates purely from a label name.

### 5.1. Check Preview signup vs. org enablement

Having a signup link does not prove the org was granted access. Records must state current status, which orgs are enabled, and who can confirm.

If a feature adds convenience, teams can keep working via existing methods while waiting. If it is a mandatory link in incident detection, finish availability proof before relying on it.

Also distinguish feature Preview from RBAC permission Preview. Certain permissions appear in the UI before enforcement begins; permissions docs cover this transition. [Datadog Role Permissions Documentation](https://docs.datadoghq.com/account_management/rbac/permissions/).

A test succeeding today may not prove an identity has sufficient permissions once enforcement starts. When documentation notes transition dates, schedule config reviews around them.

## 6. Verify permissions and operational identities

List required actions instead of asking "do we have a Datadog account?":

| Deployment role | Typical actions to verify |
| --- | --- |
| Collector component | Send right telemetry types to target organization |
| CI or Terraform tooling | Read, create, or update right resource types |
| On-call responder | Read metrics/logs/traces, open investigation assets |
| Config administrator | Tune sampling, retention, or settings within assigned scope |
| Usage tracker | Read usage figures and governance data sources |

Never use administrator rights in a demo to claim all groups above work. Verify using the actual identities, exact resources, and operations to be used.

Datadog separates role permissions from granular controls on specific resources like dashboards or notebooks. [Access Control Documentation](https://docs.datadoghq.com/account_management/rbac/). Thus, account-level permissions alone cannot explain every failure to access a restricted resource.

### 6.1. Pick authentication mechanisms per current component

API keys, application keys, client tokens, and access tokens serve different contexts. Datadog documentation currently recommends Personal Access Tokens or Service Access Tokens for new integrations; browser/mobile apps use client tokens to submit data rather than embedding API keys client-side. [API and Application Keys Documentation](https://docs.datadoghq.com/account_management/api-app-keys/).

When deploying a specific tool, check which mechanisms that tool's version supports. Never swap credential variable names based on another tool's example and treat migration as done.

Record in evaluation files:

```text
Operational identity:
Organization:
Component type: Agent / SDK / API client / Terraform / human user
Auth mechanism supported by tool:
Required permissions or scopes:
Read operations tested:
Write operations needed and test results within permitted scope:
Credential store and responsible owner:
```

Records must never contain secret values. Secret store names and permission scopes suffice for operations and audits without copying credentials into notes.

### 6.2. Do not diagnose every error as a missing plan entitlement

When hitting access errors or missing data, check multiple causes:

- Wrong site or organization.
- Wrong credential type, mismatched key, or insufficient scope.
- Resource-specific permissions differing from account permissions.
- Feature not enabled or account lacking eligibility.
- Valid query syntax targeting wrong service, env, or time window.
- Data unsent, within processing delay, or dropped by sampling/retention.

HTTP codes or error messages are leads tied to the endpoint, not sole proof of entitlements. Save request IDs if returned, endpoint, timestamp, and eliminated causes; those details give admins or support concrete questions to resolve.

## 7. Check versions and technical dependencies

Evaluate along the entire deployment chain:

```text
Operating system / architecture / runtime
          ↓
Agent / Cluster Agent / Collector if used
          ↓
Tracer / Browser or Mobile SDK / integration
          ↓
Data transmission path and endpoint
          ↓
Products and features to use
          ↓
API client / Terraform provider / operational tools
```

This is a dependency checklist; a given deployment may not contain every component in the chain. Fill in only components that actually exist.

### 7.1. Build a compatibility matrix for the target environment

| Component | Actual value to record | Where to check |
| --- | --- | --- |
| OS and CPU architecture | Version, x86_64/ARM64 or other | Supported Platforms and platform install guides |
| Runtime/framework | Specific JDK, .NET, Node.js, Python, or framework | Tracer/integration compatibility and feature docs |
| Agent | Installed version, install method, effective config | Feature requirements page and release notes |
| SDK or tracer | Packaged and running version | Compatibility, upgrade guide, release notes |
| Kubernetes/containers if used | Platform version, chart/operator, runtime | Deployment method docs |
| API client/provider | Pinned version | Schema and release-matched docs |
| Add-on features | Specific prerequisites of needed capability | Feature setup/requirements page |

Datadog publishes Supported Platforms by OS, architecture, and Agent version. That a package installs does not replace checking platform support in that table. [Agent Supported Platforms Documentation](https://docs.datadoghq.com/agent/supported_platforms/).

An Agent version sufficient for basic metrics does not automatically cover every specialized capability. Check feature-specific requirements including libraries, runtime privileges, or deployment modes where documented.

### 7.2. Read release notes and upgrade guides before choosing versions

Official release sources to start from include [Datadog Agent Releases](https://github.com/DataDog/datadog-agent/releases), [Java Tracer Releases](https://github.com/DataDog/dd-trace-java/releases), and [Browser SDK Releases](https://github.com/DataDog/browser-sdk/releases).

After choosing a release, save the exact tag or release link in records rather than just linking to "latest." Review config changes, defaults, known bugs, and migration steps affecting your deployment path.

Do not pick a fixed version simply because it appeared in an old tutorial. Nor set everything to "latest" at the cost of reproducibility. Choose versions after reading requirements and testing, then pin them in deployment packages so environments share verified inputs.

### 7.3. Separate API version from client version

Datadog provides v1 and v2 APIs; client documentation specifies matching the API section to the endpoint in use. [API Reference Documentation](https://docs.datadoghq.com/api/latest/).

"Using the latest client" does not mean every endpoint moved to v2. Read exact paths, schemas, required fields, auth methods, and permissions per operation. If current docs show a new field not yet supported by your pinned client/provider, confirm upgrade paths or compatibility workarounds before building automation around it.

### 7.4. For Terraform, check exact provider version and validation scope

Docs on development branches or `latest` paths help discover features without proving your installed release includes that resource or field. Check the pinned version against matching release docs.

Terraform uses a dependency lock file to record provider selections; the lock file does not currently lock remote module versions the same way. Therefore, manage both provider constraints/locks and module versions properly. [Terraform Dependency Lock File Documentation](https://developer.hashicorp.com/terraform/language/files/dependency-lock).

In a properly configured test workspace, syntax and structure can be checked via:

```shell
terraform init -backend=false
terraform validate
```

`terraform validate` checks syntax and internal consistency; it does not verify remote services or provider APIs. [terraform validate Documentation](https://developer.hashicorp.com/terraform/cli/commands/validate).

Thus, passing validation does not prove the organization holds entitlements, credentials hold permissions, or backends accept the resource. Appropriately scoped tests are still needed during real evaluation. These commands illustrate deployment workflows and do not replace checking account status.

## 8. Verify data paths and operational conditions

A supported, entitled feature still fails if data never reaches the right destination.

Datadog notes Agent traffic initiates outbound from the Agent to Datadog; destinations depend on service and site. The Network Traffic page provides a site selector for reading exact destinations. [Agent Network Traffic Documentation](https://docs.datadoghq.com/agent/configuration/network/).

Inspect the real path:

1. Where does collection run: host, pod, sidecar, gateway, or user device?
2. Which endpoints does it use for each data type sent?
3. Do DNS, proxies, and connectivity work from that exact environment?
4. Is data accepted, or are there send errors, retries, or drops?
5. Does data carry `service`/`env`/`version` tags as designed?
6. Is it retained in the dataset on-call queries?

A test from a laptop does not prove production pods traverse proxies cleanly. Reaching metrics endpoints does not prove log or trace ingestion works.

### 8.1. Prove the investigation path, not just ingestion

Run a controlled test scenario: a slow request or test error in the target environment. Verify operators can open the metric, representative trace, and needed logs in the same window.

Where correlation is required, confirm linking data exists and is queryable within the right scope. If each product holds isolated telemetry yet cannot connect into the required investigation journey, document the missing link.

### 8.2. Include retention and usage in pilots

A low-traffic pilot can look smooth yet hide peak-hour volume. Measure baselines for accruing usage dimensions and establish tracking before scaling up.

Finalized usage represents hourly processed usage and may differ from contract-billed amounts. Usage sources require `usage_read` permission and carry product-specific delays. [Finalized Usage Metrics Documentation](https://docs.datadoghq.com/account_management/billing/usage_metrics/finalized_usage_metrics/).

Record "data sending confirmed" and "usage understood for operations" separately. If finalized figures are still within delay, schedule a reconciliation check; never enter 0 for missing values to close an evaluation.

## 9. Read current documentation via a repeatable process

Docs, plans, client versions, and account statuses can shift independently. Even a valid link must be read in context at evaluation time.

### 9.1. Match sources to the questions they answer

| Question | Priority source to check | Limitation of evidence |
| --- | --- | --- |
| What does the feature require? | Setup, requirements, product compatibility | Does not prove target org has it enabled |
| Is it on the target site? | Site-selected docs and availability info | Does not prove plan or user permissions |
| What terms does the org have? | Plan & Usage, account details, applicable agreements | Does not prove runtime compatibility |
| What does the target version support? | Release notes, upgrade guides, tag-matched docs | Does not prove deployment config is valid |
| Which fields does the API/resource take? | API Reference and pinned client/provider schema | Does not prove org permits the operation |
| Does the data pipeline work? | Pilot results, queries, received telemetry | Proves only tested scope and timestamp |
| Can on-call use it? | Run scenarios under exact operational identities | Does not replace usage checks at scale |

Blogs, videos, and tutorials help grasp concepts or discover feature names. For version requirements, account terms, and deployment configs, trace current official documentation and verify in target environments.

Do not read only search snippets. Open the page to inspect requirements, notes, platform tabs, site selector, and limitations. Introductory paragraphs often omit constraints placed near the bottom.

### 9.2. Record doc context alongside links

A note reading "per docs" is hard to re-verify. Important evidence should include:

```yaml
capability: "Observability capability under evaluation"
question: "Specific condition being verified"
site: "Target site"
organization: "Org name or ID matching internal records"
platform: "OS, runtime, installation method"
component_version: "Planned deployment version"
document_url: "Official page or release/tag URL"
document_section: "Requirements / Setup / Limitations / Migration"
checked_at: "YYYY-MM-DD"
conclusion: "Verified / Conditional / Unverified / Unsuitable"
evidence: "Doc findings and related test outputs"
owner: "Responsible team or person"
review_trigger: "Changes requiring re-evaluation"
```

This is an internal evaluation record template, not a Datadog config schema. It holds no credentials and does not replace product configuration.

Reading dates show whether conclusions are recent, yet never make conclusions permanently true. More importantly, record applicability conditions and review triggers.

### 9.3. When docs and environment mismatch

If docs describe a feature absent in the org, check site, org, plan, activation, permissions, and version in sequence before editing data or widening permissions.

If the UI shows an option missing from older docs, check release notes or current setup pages. If APIs and clients differ in schemas, note the endpoint alongside your client version and locate release-matched docs.

When uncertainties remain, ask a scoped question:

> For this organization, on this site, using this component and version, is the capability behaving as described supported, and what activation steps are needed?

Concrete questions help account admins or support verify missing pieces. Never treat silence or missing info as confirmation of support.

## 10. Scenario: evaluating RUM without Limits before rollout

Suppose the `shop-web` operations team uses Browser RUM and wants to prioritize keeping error or slow sessions. They read RUM without Limits docs and plan to raise session sampling, add retention filters, and retain replays to investigate checkout.

Documentation notes RUM without Limits decouples ingestion from indexing and outlines verifying eligibility and migration steps. Raising session sampling can impact replay and APM ingestion, so related rates need reviewing. [RUM without Limits Documentation](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/).

### 10.1. Turn the proposal into verification conditions

| Evaluation dimension | Evidence needed in scenario |
| --- | --- |
| Goal | Enough error/slow sessions for on-call to investigate checkout |
| Site and org | Identify target org, select matching site in docs, check availability |
| Plan and activation | Current RUM model, trial if any, and org feature status |
| SDK | Running version, migration prerequisites, and effective config |
| Replay | Before/after rates and recording start conditions |
| Tracing | Correlation config, related sampling, and APM baseline |
| Retention | Groups to keep, rule order, and test results |
| Operations | Usage dashboard, owner, and rollback plan |

All outcomes below are hypothetical illustrations of the workflow and do not reflect a real organization.

### 10.2. Example evaluation outcome

The team confirmed site/org, verified the SDK, and got basic RUM data flowing. However, post-trial entitlement status remains unconfirmed; the identity managing production retention has also not been tested.

An appropriate conclusion is:

- Basic RUM path has working pilot evidence.
- Migration to the new retention model retains two open conditions.
- Sampling changes are not yet rolled out across all of production.
- Continue gathering evidence on entitlements and management identities; keep current operating configuration meanwhile.

Do not label the entire plan "undeployable" while basics still work. Nor mark migration ready solely because an administrator can view the Retention Filters page.

### 10.3. Finish testing once conditions clear

Within the selected scope, generate normal, error, and slow test sessions; verify intended sessions appear as designed. Open representative replays if applicable, trace links where mandatory, and inspect usage across connected dimensions.

Compare against pre-change baselines to catch unintended impacts. If RUM meets targets while APM ingestion climbs beyond assumptions, record adjustments needed; never view retention results while ignoring linked tracing paths.

Final outcomes must clarify "ready for which scope." Piloting one web app does not prove legacy mobile apps or separate organizations meet the same prerequisites.

## 11. Decision-making and deployment handoff

Use internal statuses with clear meanings per capability:

| Status | Meaning in evaluation record |
| --- | --- |
| Verified | Evidence confirms mandatory prerequisites within recorded scope |
| Conditional | Specific open items known; owner and completion plan exist before relying on it |
| Unverified | Insufficient info or mandatory checks not yet tested |
| Unsuitable | Current evidence shows option fails requirements or target scope constraints |

Labels above are team-defined, not default Datadog statuses. Overall status must reflect mandatory requirements, not a percentage of filled cells.

If 9 optional items pass while one mandatory item fails, never use "90% complete" to rely on it in production. Conversely, an unavailable optional item can stay out of rollout if core options meet agreed goals.

### 11.1. Concise decision record, sufficient for re-verification

A handoff template:

```text
Observability goal and deployment scope:
Site / organization / environment:
Mandatory capabilities:
Optional capabilities included or deferred:
Confirmed plan, trial, or usage conditions:
Selected components and versions:
Tested identities and permissions:
Links to requirements, release notes, and context-matched docs:
Pilot results per mandatory question:
Usage baseline and expected scale impact:
Open conditions, owner, and target completion date:
Post-deployment monitoring plan:
Rollback plan if outcomes miss targets:
Conclusion: which scopes are ready, which are not:
Evaluation date and review triggers:
```

No need to copy entire doc pages into records. Keep links alongside concise conclusions, reproducible configs, and key test evidence. Clearly separate documented facts, account-confirmed items, and pilot inferences.

### 11.2. Define post-rollout checks

A successful rollout simultaneously confirms:

1. Telemetry arrives at the right site/org with required identifiers.
2. Critical error or latency scenarios can be investigated.
3. On-call and automation run operations under chosen identities.
4. Sampling, retention, and cross-product links behave as designed.
5. Usage is monitored via exact sources, units, and scopes.
6. Conditional pilot items were resolved or remain outside dependency boundaries.

Gather evidence from the post-rollout system rather than reusing demo screenshots. If checks fail, use recorded details to guide fixes or rollbacks.

### 11.3. When should re-evaluation occur?

No need to redo everything from scratch after every minor tweak. Define triggers that invalidate prior conclusions:

- Switching sites, organizations, or environment splits.
- Changing plans, ending trials, or altering usage terms.
- Upgrading Agents, SDKs, tracers, runtimes, providers, or modules.
- Features transitioning release stages, API/field deprecations, or permission enforcement starting.
- Changing operational identities, scopes, or resource access controls.
- Changing sampling, retention, routing, or links into another product.
- Traffic or emitter scaling that breaks old volume assumptions.

Assign owners to triggers: e.g., platform teams watch Agent upgrades, app teams watch SDK/runtime updates, account admins watch plans/trials. Conclusions update incrementally where changes occur instead of letting the entire record grow stale.

## 12. Practice exercise

Select one capability planned for Datadog: an APM–Logs investigation path, a retention mode, an integration, or a Terraform-managed resource. Without an account, complete the documentation portions and mark account checks as unverified.

### 12.1. Create a one-page evaluation sheet

1. Write an error or latency scenario the capability must help investigate.
2. Separate mandatory features from optional items.
3. Record target site, org, and platform; never assume from public examples.
4. Open official docs, pick matching site/tabs, and extract requirements.
5. Check plan or trial status where available; leave unknowns marked unverified.
6. Record actual component versions and planned release tags.
7. List on-call and automation actions to check permissions.
8. Design a small test proving both data path and investigation path.
9. Pick usage dimensions to monitor as adoption scales.
10. Conclude ready scope, open conditions, and action owners.

No trials, plan changes, or production deploys are required to complete documentation evaluation. If a permitted test environment exists, fill experimental results into the corresponding cells.

### 12.2. Self-check questions on outputs

Another reader reviewing the record should be able to answer:

- Do the docs refer to the exact site, platform, and version?
- Are usage rights confirmed or merely relying on trial/demo access?
- Can chosen versions be reproduced from deployment packages?
- Did configs and tests use the actual operational identity?
- What was proven with real data vs. what remains an assumption?
- When conditions change, does everyone know which section needs re-checking?

A good outcome is a decision with clear scope and evidence. It tells deployment teams which capabilities are ready now, which prerequisites must finish first, and how effectiveness and usage will be monitored once live.
