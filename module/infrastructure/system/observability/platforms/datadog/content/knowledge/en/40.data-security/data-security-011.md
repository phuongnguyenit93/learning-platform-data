# Distinguishing Extended Security Products from Telemetry Protection Policies

## 1. Lesson Goal

Datadog includes capabilities for performance observability, threat detection, posture assessment, and sensitive data processing. These capabilities may share underlying data or interfaces, yet they answer different questions. During deployment, you must know which layer an issue belongs to in order to choose the right tools, owners, and evidence.

This lesson belongs to the **Data Security** chapter and focuses on two decision groups:

- **Security capabilities for monitored systems**: detecting suspicious behavior, vulnerabilities, risky configurations, or attacks against applications.
- **Telemetry protection policies**: defining which data is collected, where it is processed, who can view it, how long it is kept, and where it is distributed.

Both groups can coordinate during the same incident. For example, detecting a suspicious request may require logs and traces; those logs and traces must still comply with policies on secrets, user data, and access control.

After this lesson, you should be able to:

1. Classify a requirement by security goal vs. telemetry protection goal.
2. Recognize the roles of Cloud SIEM, Cloud Security, App and API Protection, and related products.
3. Point out what remains unproven merely by turning on a product.
4. Build a matrix of responsibilities, data, and verification.
5. Evaluate changes alongside operational and cost impacts.

System names, events, and metrics in this lesson are **simulated scenarios**. Product names and scopes were checked against Datadog documentation as of 2026-11-29; verify actual capabilities by site, runtime, plan, and organization configuration.

## 2. Two Different Questions Need Two Types of Evidence

Datadog separates **Reducing Data Related Risks**, on protecting data sent to Datadog, from its cloud and application security product docs. That is a useful starting point for reading scopes accurately. [Reducing Data Related Risks](https://docs.datadoghq.com/data_security/)

| Question | Goal Type | Appropriate Evidence |
| --- | --- | --- |
| Is there anomalous login activity? | Threat detection | Event sources, rules, signals, and investigation |
| Does a cloud role hold excessive permissions? | Posture or cloud identity assessment | Findings, actual configs, and resource scope |
| Was a request blocked by a protection mechanism? | Application or infrastructure prevention | Mode, enforcement decision, and request outcome |
| Did a secret enter logs? | Telemetry protection | Pre/post-processing content and collection scope |
| Who can view payment traces? | Data access control | Identities, policies, and query results |
| Does Replay capture user content? | Collection and privacy | SDK config plus UI test case |
| How long is ingested data retained? | Data lifecycle | Retention and corresponding storage locations |

A security signal does not answer who can read raw logs. A chart free of secrets does not prove the application is free of vulnerabilities.

```mermaid
flowchart LR
    A["Systems and users"] --> B["Selected telemetry"]
    B --> C["Performance observability"]
    B --> D["Security detection and investigation"]
    E["Collection, processing, and permission policies"] --> B
    E --> C
    E --> D
    D --> F["Response decisions"]
    F --> G["Verify impact and outcome"]
```

This diagram is the lesson's analytical model. A change on the security branch must be evaluated alongside data policies governing sources and outputs.

## 3. What "Extended Products" Means in This Lesson

In this lesson, "extended security products" refers to capabilities serving system security goals beyond basic observability operations. This is a scoping lens, not a commercial bundle name or promise that a feature is available on every account.

Datadog Security currently lists Cloud SIEM, Code Security, Cloud Security, App and API Protection, AI Guard, Workload Protection, and Sensitive Data Scanner. Products may share context yet retain distinct configurations and purposes. [Datadog Security](https://docs.datadoghq.com/security/)

Before using a capability, document clearly:

```text
Goal to solve:
Proposed product or feature:
Required data sources:
Host/service/repository/cloud account scope:
Support prerequisites:
Detection-only or active enforcement mode:
Required admin permissions:
Recipients and handlers of results:
Usage terms and cost to confirm:
```

Do not infer from an installed Agent or SDK that all security features are active. Similarly, seeing a menu item does not prove data sources, rules, permissions, and response workflows are sufficiently configured.

This lesson's scope is identifying and coordinating layers. It does not require enabling products, starting trials, adding integrations, or changing live systems.

## 4. Goal Matrix of Capability Groups

| Group | Primary Question to Start | Typical Outputs to Evaluate |
| --- | --- | --- |
| Cloud SIEM | Are there threat signs across event sources? | Signals, related events, investigation outcomes |
| Cloud Security | Are there misconfigs, cloud identity risks, or vulnerabilities to prioritize? | Findings and resource context |
| App and API Protection | What behaviors or risks face apps/APIs? | Attack context, endpoint findings, protection results when configured |
| Code Security | What issues exist in code, dependencies, or secrets across SDLC? | Findings tied to code/repository/runtime |
| Workload Protection | Is there suspicious runtime behavior on workloads? | Events, signals, findings, and corresponding actions |
| Sensitive Data Scanner | Is there sensitive data within scanned scope? | Matches, findings, and source-dependent actions |
| Telemetry policies | Which data may be collected, viewed, stored, and forwarded? | Rules, configs, and verification outcomes |

Rows represent a map of questions. They do not mean products operate in complete isolation; one event may require coordinating multiple layers. Detailed descriptions and official sources follow in subsequent sections.

For example, a secret exposed in a repository and a secret appearing in production logs are two separate places to address. A repository finding locates the leak source; already-ingested logs require separate data and credential handling.

## 5. Cloud SIEM: Event-Based Detection and Investigation

Cloud SIEM analyzes and correlates security data from cloud and on-prem systems, generating security signals for investigation and response. It integrates with Log Management and offers retention and query options matching needs. [Cloud SIEM](https://docs.datadoghq.com/security/cloud_siem/)

Simulated scenario:

```json
{
  "event_kind": "authentication_attempt",
  "service": "checkout-api",
  "env": "lab",
  "principal_ref": "USER-LAB-07",
  "result": "failure",
  "reason_code": "INVALID_CREDENTIAL",
  "source_ref": "SOURCE-LAB-A"
}
```

This is a self-authored event for analysis, not a mandatory Cloud SIEM schema.

Security teams may ask about failure sequences, multiple sources, or follow-up activity. Telemetry teams must ask different questions:

- Does the raw credential need to be sent?
- Can `principal_ref` use an appropriate identifier instead of personal info?
- Are source and timestamp parsed accurately?
- Who can view raw events and signals?
- Are results sent to tickets or broad channels?
- How long is investigation retention needed?

A rule detecting anomalous logins can still function with a well-designed event, yet essential fields must be verified intact after processing. Conversely, redacting the entire event can break correlation.

Seeing a signal proves the rule and data produced a detection in that scope. Zero signals may mean no matching behavior, missing sources, disabled rules, broken parsing, or unmet conditions. Check both coverage and input data before concluding.

Enabling Cloud SIEM does not replace collection choices, read permissions, or handling secrets in logs. Those decisions require separate configurations and evidence.

## 6. Cloud Security: Cloud Configuration Differs from Permissions Inside Datadog

Cloud Security provides posture evaluation, identity risks, vulnerabilities, and security context across cloud infrastructure. Documentation describes areas such as Misconfigurations, Identity Risks, and Vulnerabilities, collected via Agent or agentless depending on feature. [Cloud Security](https://docs.datadoghq.com/security/cloud_security_management/)

Distinguish two permission spaces:

| Space | Simulated Example | Who Must Act |
| --- | --- | --- |
| Monitored system | Application's cloud role has overly broad permissions | Cloud account owner and security team |
| Datadog | Engineer's role can read logs beyond duties | Datadog access owner and data owner |

A finding on a cloud role does not fix a viewer's Datadog role. A Datadog data policy also does not narrow an application's cloud permissions.

Analysis example:

```text
Mock finding:
A workload has read permissions on a cloud resource set broader than its duty.

System security questions:
- Which permissions are actually needed?
- Which workload uses them?
- Does tightening break valid tasks?

Telemetry questions:
- Which resource details does the finding contain?
- Which teams can view it?
- Is sensitive data inside metadata or explanations?
- Who receives notifications and copies?
```

Posture findings must be cross-checked against current state and duties. "Zero findings" does not prove every cloud account was scanned; know integration scope, enabled features, and data freshness.

A strong posture score under active rules does not prove telemetry privacy, retention, or sharing policies are satisfied. Tie conclusions to the exact criteria and scope verified.

## 7. App and API Protection: Detection, Posture, and Protection Must Each Be Confirmed

App and API Protection (AAP) includes API discovery/posture, attack detection, and runtime protection. Documentation describes In-App WAF and Exploit Prevention subject to support prerequisites. The older name ASM may still appear in docs or legacy configs. [App and API Protection](https://docs.datadoghq.com/security/application_security/)

When evaluating a request during an incident, separate three questions:

| Question | Needed Evidence |
| --- | --- |
| Was suspicious behavior detected? | Signals or events with rule and context |
| Was a blocking action taken? | Mode, enforcement decision, and outcome |
| How is request data protected? | Collected portions, scrubbing, permissions, and storage |

Do not infer "detected" means "blocked." Nor infer "request blocked" means "all request contents were scrubbed in telemetry."

Simulated plan example:

```text
Application: checkout-api in lab
Goal: Understand detection capability on authorized test cases
Must confirm:
- Service and runtime support selected features.
- Active mode and rules.
- Which diagnostic data is logged.
- Who can read and edit configs.
- How impact on legitimate requests is monitored.
```

This lesson provides no attack payloads and does not ask for testing against live systems. The purpose is designing evidence for an organizationally authorized change.

AAP can use trace context to assist investigation. Data flowing into security workflows increases the need to know data paths and permissions rather than eliminating that need.

## 8. Code Security and Workload Protection Examine Different Layers

Code Security covers code, dependencies, runtime code, secrets, and IaC analysis. Results uncover issues in repositories or running services depending on features used. [Code Security](https://docs.datadoghq.com/security/code_security/)

Workload Protection monitors runtime activity such as files, network, and processes, producing events, signals, or findings. Response actions depend on enforcement configs; detection and enforcement are steps requiring separate confirmation. [Workload Protection](https://docs.datadoghq.com/security/workload_protection/)

Comparison example:

| Simulated Observation | Security Question to Handle | Telemetry Policy Still Needed |
| --- | --- | --- |
| Secret found in repository | Is credential still valid, is leak source fixed? | Are copies in logs, CI output, or snapshots? |
| Vulnerable dependency | Version, usage scope, and remediation? | What data do traces/findings hold, who views? |
| Suspicious process activity | Legitimate activity or not, blast radius? | Do command lines or runtime context hold secrets? |
| Risky IaC configuration | How to update code and deploy? | How widely are findings and resource info shared? |

If a scanner spots a secret in code, fixing the repository does not prove previously collected logs lack that secret. If a process is blocked, diagnostic data about that process still has its own lifecycle.

AI Guard is another example of protecting AI application runtime behavior. Governing AI behavior does not automatically define permissions, retention, or telemetry content for that application. [AI Guard in Datadog Security](https://docs.datadoghq.com/security/#ai-guard)

A helpful distinction is naming the **protected object**: code, dependencies, workloads, APIs, AI behavior, or data sent to the platform. An organization may need multiple objects simultaneously while accepting each goal separately.

## 9. What Decisions Constitute a Telemetry Protection Policy

Policy is an organizational requirement; tool configuration is one way to implement that requirement. Buying, enabling, or installing a product does not substitute for defining requirements.

| Policy Layer | Decision Required | Simulated Example |
| --- | --- | --- |
| Collection | Which data is genuinely needed to debug? | Keep reason codes, drop raw credentials |
| Processing | Where to scrub and via which mechanism? | Pre-upload for fields forbidden from transmission |
| Identity | What identities do users and automations use? | SSO for humans, service accounts for jobs |
| Data permissions | Who needs to view which data types and scopes? | Service owners read assigned logs |
| Resource permissions | Who edits dashboards, rules, or pipelines? | Only assigned team modifies configs |
| Lifecycle | How long to retain and how to handle old data? | Retention per confirmed purpose |
| Distribution | Where do results go? | Restricted-access tickets without raw payloads |
| Cost | How much data collection and scanning fits? | Clear scope with usage observation |
| Verification | How do we know the policy works? | Mock markers and representative accounts |

Datadog provides data processing controls by source such as logs, SDK traces, RUM, and Agents. Transport protection, storage, and data-reduction tools are coordinated parts of a shared responsibility model between platform and users. [Reducing Data Related Risks](https://docs.datadoghq.com/data_security/)

Self-authored business rule example:

```text
Permitted to collect:
- service, env, version
- error codes and processing status
- organization-approved correlation IDs
- duration, retry count, and dependency needed to debug

No need to collect:
- raw credentials
- entire requests/responses just for debug convenience
- private content unrelated to symptoms

Requires separate decision:
- user identifiers
- detailed business data
- snapshots and replays
- copies exported outside the system
```

This is a discussion template, not a default policy for every organization. Data owners must confirm which values are truly needed and which scopes are allowed.

## 10. Sensitive Data Scanner Sits at the Intersection of Both Goal Groups

Sensitive Data Scanner appears in the Security section yet can also implement telemetry protection controls. Therefore, do not classify tools solely by menu placement.

Documentation notes SDS can detect sensitive data in telemetry, repositories, and cloud storage; supported actions differ by source. In cloud telemetry scanning, data reaches backend before processing. For repositories or cloud storage, detection capability does not mean the tool automatically redacts source data. [Sensitive Data Scanner](https://docs.datadoghq.com/security/sensitive_data_scanner/)

Self-authored analysis table:

| Goal | What Must Be Proven |
| --- | --- |
| Know if secrets appear in source | Rule detected representative cases in scan scope |
| Prevent raw values leaving environment | Pre-upload mechanism actually processed them |
| Keep matching values out of displayed telemetry | Scan scope, action, and post-processing data |
| Allow only one team to view | Data policy and verified test identities |
| Render exposed credential unusable | Revoked at issuing system |
| Handle existing copies | Per data workflow and storage locations |

SDS's Mask action can be viewed back by users holding `data_scanner_unmask`. Sampled scanning does not permit obfuscation actions per current documentation. [SDS telemetry setup](https://docs.datadoghq.com/security/sensitive_data_scanner/setup/telemetry_data/)

Thus, records should capture full details rather than just "scanner enabled":

```text
Scanned sources:
Filter and scanned fields:
Rule:
Action on match:
Processing location:
Out-of-scope data:
Rule edit and unmask permissions:
Mock markers tested:
Results preserved for investigation:
```

The same tool can serve both detection and data processing, yet each configuration must be verified against its exact goal. A secret finding does not prove the secret was revoked or all copies deleted.

## 11. Distinguish Security Config Permissions from Data Read Permissions

Security products also use access control. Datadog distinguishes permissions on detection rules, suppressions, or dynamic severity from permissions on security data. Data Access Control includes scopes such as Security Signals, Workload Protection Agent Events, and Security Findings depending on support status; some capabilities remain in Preview. [Security Access Control](https://docs.datadoghq.com/security/access_control/)

Four identities that may appear in one workflow:

| Identity | Role in Example | Permissions to Review Separately |
| --- | --- | --- |
| Application user | Sends requests to checkout | Application permissions |
| Workload cloud identity | Accesses cloud resources | Environment IAM |
| Datadog analyst | Views signals, traces, logs | Roles and data/resource policies |
| Response automation | Calls APIs or edits configs | Service account, scopes, and target permissions |

Do not use an analyst's Datadog role to infer permissions of response automation. A workflow may run via a separate connection or identity needing separate governance.

Similarly, permission to edit detection rules does not prove permission to read all underlying data referenced by rules. Build an action matrix:

```text
View findings:
Edit rules:
Create suppressions:
Read raw logs:
Open traces:
Run responses:
Edit connections:
Send results externally:
```

For each line, specify identity, scope, and accountable person. SOC management of a product does not strip service owners of data governance decisions.

When users need temporary access for an incident, record purpose, scope, and review milestone. Do not let emergency access turn into unreviewed broad privileges post-incident.

## 12. Evaluate Evidence by Goal

Findings, signals, monitor alerts, and privacy checks mean different things.

| Evidence Type | Can Support | Does Not Prove by Itself |
| --- | --- | --- |
| Security signal | Data matched detection logic within scope | All sources protected or all behavior blocked |
| Config finding | State needing assessment or remediation | Resource was definitely exploited |
| Blocking outcome | One protective action ran in that case | No other attack paths remain |
| Post-redact log | Matched value was processed in record | Data never left the environment |
| Data policy test | Test identity restricted in chosen case | All identities and products share the limit |
| No signal | No detections observed in that window | Zero risk or complete coverage |
| Healthy dashboard | Metrics per displayed query look good | All data policies satisfied |

In records, capture:

```text
Statement to verify:
Source:
Scope:
Timestamp and timezone:
Related config/rule:
Direct observation:
Interpretation:
Limitations:
Next step:
```

For example, "no login signals in 15 minutes" must accompany whether login event sources are active. "No marker seen in logs" needs proof the event was actually ingested and queried over the right window.

Severity or priority aids triage yet does not replace content verification. When two tools use different severities, read definitions and context instead of treating them as a single scale.

## 13. Simulated Scenario: Checkout Errors, Suspicious Behavior, and Secrets in Logs

Scenario built for this lesson:

```text
Service: checkout-api
Environment: lab
Window: 2026-11-26 10:00–10:20 UTC
Symptom: request errors spiked after an application change
```

Simulated observation ledger:

| ID | Observation |
| --- | --- |
| E01 | Error-rate monitor alerted on checkout |
| E02 | Sample trace shows repeated retry branch |
| E03 | A security signal recorded activity sequence needing investigation |
| E04 | Exception log contains mock secret marker `LAB_SECRET_CASE_011` |
| E05 | A cloud finding shows a workload's permissions need review |
| E06 | No evidence of blocking action in this case |
| E07 | An account outside the owning team still viewed mock logs |
| E08 | After fixing retry, errors dropped, yet E04 and E07 still need handling |

There are at least four workstreams:

| Workstream | Question | Output |
| --- | --- | --- |
| Reliability | Why did retries cause errors? | Failure mechanism, app fix, recovery confirmation |
| Security investigation | What does activity in E03 mean? | Evidence, scope, and response decision |
| Telemetry protection | Why did marker enter logs and who saw it? | Source fix, policies, and existing-data handling |
| Cloud configuration | Are permissions in E05 necessary? | IAM review and verified changes |

Do not use E03 to claim that activity caused E01 without an evidence chain. Nor use E08 to close secret and data permission items: fewer application errors do not automatically fix logs or reader permissions.

Remediation plan can record:

```text
Checkout owner:
- Investigate retry branch from E02.
- Fix and verify with mock requests.

Security responder:
- Assess E03, gather supporting and refuting evidence.
- Confirm E06: unknown whether blocking occurred.

Telemetry owner:
- Remove marker from exception logs.
- Use mock data to test pipelines and permissions.
- Handle old data within defined scope.

Cloud owner:
- Assess E05 against workload duties.
- Prepare permission changes with criteria confirming valid tasks.
```

This is an analytical plan, not actions already run in production.

## 14. Assign Accountability Across SRE, App Owners, and Security

A product does not automatically decide who handles its results. Agree upfront before putting new sources into operation.

| Task | Primary Lead in Example | Collaborators |
| --- | --- | --- |
| Choose log and span fields | Application owner | SRE, data owner |
| Manage pipelines | Observability team | Application owner and security |
| Tune detections | Security team | Data source owner |
| Fix code or dependencies | Application owner | Security team |
| Fix cloud IAM | Cloud account owner | Security and workload owner |
| Grant Datadog permissions | Access admin | Data owner and receiving team |
| Manage retention | Data owner and platform | Relevant investigation teams |
| Run automated responses | Workflow owner | Target system owner |
| Handle exposed secrets | Credential owner with IR team | Telemetry and app owners |

This table is a responsibility template to replace with real org structures. Every task should have one primary accountable person or team, not just a list of co-tagged teams.

A good handover includes question, scope, evidence, unknowns, and action requested. For instance, "need cloud owner to confirm whether permission X still serves task Y" is clearer than "security please check this finding."

If a data policy change removes a field used for detection, pipeline and detection owners must evaluate together. If a rule requests adding a sensitive field, data owners must co-decide collection and permissions rather than simply ramping up logging for extra context.

## 15. Acceptance Along Two Independent Axes

A change can satisfy detection goals without meeting data goals, or vice versa. Therefore, two sets of criteria are needed.

| Axis | Acceptance Question | Minimal Evidence |
| --- | --- | --- |
| Security capability | Are representative cases detected and handled right? | Source, rule, signal/finding, mode, and outcome |
| Telemetry protection | Do collected data and permissions meet policy? | Mock markers, post-processing data, test identities, storage locations |

Simulated practice matrix:

| Case | Security Expected | Telemetry Expected | Actual |
| --- | --- | --- | --- |
| S1: valid event | Generates no out-of-design detections | Needed fields remain present | Not tested |
| S2: test event sequence | Produces result per chosen rule | Raw credentials unnecessary | Not tested |
| T1: mock secret marker in source | Per chosen scanner or pipeline rule | Marker handled per goal | Not tested |
| A1: out-of-team account | Per granted functional permissions | Sees no out-of-scope data | Not tested |
| R1: change field serving detection | Rule stays functional or gap is known | No excess data added | Not tested |
| C1: source loses data | Way to detect coverage gap exists | Do not conclude "safe" from silence | Not tested |

A signal appearing in S2 is insufficient to mark T1 or A1 passing. A marker masked in T1 also does not prove S2 retains sufficient correlation info.

Result recording template:

```text
Goal:
Configuration and version:
Service/source/organization:
Mock data known to exist:
Expected:
Actual:
Evidence:
Limitations:
Approver:
Remaining work:
```

Only fill in actual after real observation within authorized scope. For lessons without practice accounts, complete test design and keep unconfirmed status.

## 16. Evaluate Cost and Impact Alongside Data Scope

Enabling additional capabilities can require new data sources, integration permissions, appropriate Agents or SDKs, rules, and result-handling workflows. Cost is not just one line item in a UI.

Cloud Security documentation notes event collection carries billing impact. Before applying, check current terms and usage scopes of the selected product. [Cloud Security](https://docs.datadoghq.com/security/cloud_security_management/)

In a deployment proposal, separate factors:

| Factor | Question |
| --- | --- |
| Resource scope | How many hosts, workloads, cloud accounts, services, or repositories? |
| Data volume | Which sources raise volume and are unneeded fields present? |
| Scanning and processing | Are right sources scanned at right coverage? |
| Retention | Which data is needed for routine vs. long-term investigation? |
| Runtime resources | Do Agent/SDK/pipelines impact CPU, memory, or latency? |
| People | Who triages findings, signals, and false positives? |
| Workflows | Who maintains notifications, connections, and response actions? |
| Permissions | Are extra identities or permissions needing review? |

Do not propose cutting data solely by volume. First identify which fields or sources are needed to preserve detection capability. Nor should you raise retention on all logs merely for one long-term investigation need on a small subset.

Self-authored measurement plan example:

```text
Before change:
- Volume per source.
- Parsing quality and data latency.
- Signals/findings with assigned handlers.
- Resource consumption on representative workloads.

After change:
- Where volume and usage increased.
- Whether representative cases were detected.
- Whether extra sensitive data appeared.
- Whether operational tasks still succeed.
- Whether teams keep up with results.
```

Do not fill in cost figures without your organization's data and usage terms. The table's purpose is clarifying inputs to inspect, not predicting one universal price across environments.

## 17. Deploy in Small Targets and Preserve Rollback Capability

A small plan helps isolate which change produces which outcome. Start with one representative source or service and a clear duty.

Suggested procedure:

1. State the problem to solve in one concrete sentence.
2. Pick the product or mechanism at the right layer.
3. Confirm support prerequisites and permissions.
4. Map data paths and where outputs land.
5. Finalize collection, processing, permission, and retention policies.
6. Prepare mock data and both acceptance axes.
7. Deploy within assigned scope.
8. Monitor volume, impact, and result handlers.
9. Document limits before expanding.
10. Close temporary exceptions or collection once unneeded.

Request template:

```yaml
# Discussion model authored by this lesson, not a Datadog schema.
proposal:
  question: "Detect suspicious event sequences on checkout"
  scope:
    environment: lab
    service: checkout-api
    source: authentication_events
  security_acceptance:
    - representative_test_case_matches_rule
    - owner_reviews_and_handles_outcome
  telemetry_acceptance:
    - raw_credentials_unnecessary
    - read_permissions_verified
    - data_lifecycle_documented
  operations:
    owner: checkout-and-security
    usage_review: required
    stop_condition: "Over-collection or unexpected side effects"
```

A rollback plan must recognize turning off a collection source, disabling a rule, halting response actions, and handling already-created data are distinct tasks. Turning off a product does not automatically clean up all ingested data or previously exposed credentials.

Before expanding, obtain acceptance sign-off on both axes. If any part fails to pass, record concrete limits: which sources, teams, data, and remaining steps are missing.

## 18. Common Misconceptions

| Claim | Appropriate Assessment |
| --- | --- |
| "Security is enabled so telemetry is safe" | Check every requirement: collection, processing, permissions, lifecycle, sharing |
| "Having APM means AAP protects every request" | Confirm features, prerequisites, mode, and scope |
| "Seeing a signal means it was blocked" | Look for enforcement action evidence and outcomes |
| "Cloud IAM findings equal Datadog permissions" | These are two separate identity spaces |
| "No findings means no issues" | Check coverage, sources, rules, and data freshness |
| "Fixing code removes secrets from logs" | Already-collected data and credentials need separate handling |
| "Scanner detecting means all sources auto-redact" | Actions depend on source and config |
| "Masked data means no one can view it back" | Check mechanism and unmask permissions |
| "Restricting editors restricts all viewers of data" | Separate resource permissions from data permissions |
| "Disabling product deletes its data" | Check existing data lifecycle |
| "On-call handling every finding is enough" | Need system and data owners with clear duties |
| "Good posture score satisfies all policies" | Tie conclusions to exact measured criteria and scope |

One way to sanity-check claims is adding "within what scope?" after every statement. For example, "protected" must specify service, environment, data type, identity, and time.

Also add "with what evidence?". Enabled config proves configuration status; one test case result proves behavior in that case; continuous coverage requires its own monitoring.

## 19. Practice Exercises and Handover Template

### Exercise A: Classify Requirements

For each requirement below, pick the layer(s) to address and write acceptance evidence:

1. Find suspicious login activity in logs.
2. Do not send access tokens into telemetry.
3. Only the payment team may view assigned data.
4. Find vulnerable dependencies in a service.
5. Detect cloud roles broader than duties.
6. Verify a request was blocked by a protection feature.
7. Prevent replay from capturing users' private content.
8. Revoke a credential that appeared in logs.

Some requirements span multiple layers. Specify which part belongs to security products and which belongs to data policies, instead of picking one product name for everything.

### Exercise B: Assess an Insufficient Proposal

Simulated proposal:

```text
Enable Cloud SIEM and AAP for checkout.
Then let the whole team view the Security dashboard.
That way checkout data is protected.
```

Add:

- Specific detection or protection goals.
- Data sources and support prerequisites.
- Detection vs. blocking mode.
- Data policies and viewer permissions.
- Retention and sharing paths.
- Two verification suites.
- Result handlers and how usage is monitored.

### Exercise C: Handle Scenario E01–E08

Write four short records following the workstreams in section 13. Each record needs a question, supporting evidence, unknowns, handler, and completion criteria.

Explain why reduced request errors do not close the log-with-secret item or the data-permission item.

### Exercise D: Design Failable Verification Checks

Pick one security goal and one telemetry goal. For each goal, write one case expected to pass and one case catching misconfiguration. Use mock data; do not run attacks or modify unassigned systems.

### Handover Template

```text
ISSUE
Behavior or data needing handling

SECURITY GOAL
Detection / investigation / posture assessment / prevention

TELEMETRY GOAL
What to collect, where processed, who views, retention, destinations

SCOPE
Organization/site, sources, service, env, time range

TOOLS AND CONFIG
Related products, features, rules, modes, permissions

EVIDENCE
Direct observations, expected, actual, limitations

ACCOUNTABILITY
Application, security, platform, data, and workflow owners

OPERATIONS
Usage, impact, handlers, stopping criteria

REMAINING
Gaps and owner for next steps
```

Someone completing this lesson must identify at least one capability the product supports and one aspect still needing separate policy or verification. Do not use product names as substitutes for describing actual state.

## 20. Reference Documentation

Official sources to verify product scope and data mechanisms:

- [Reducing Data Related Risks](https://docs.datadoghq.com/data_security/): protecting data sent to Datadog.
- [Datadog Security](https://docs.datadoghq.com/security/): map of product groups.
- [Cloud SIEM](https://docs.datadoghq.com/security/cloud_siem/): event analysis, correlation, and investigation.
- [Cloud Security](https://docs.datadoghq.com/security/cloud_security_management/): cloud posture, identities, and vulnerabilities.
- [App and API Protection](https://docs.datadoghq.com/security/application_security/): posture, detection, and app/API protection.
- [Code Security](https://docs.datadoghq.com/security/code_security/): code, dependencies, secrets, and IaC.
- [Workload Protection](https://docs.datadoghq.com/security/workload_protection/): runtime behavior and responses.
- [Sensitive Data Scanner](https://docs.datadoghq.com/security/sensitive_data_scanner/): sensitive data and per-source actions.
- [SDS telemetry setup](https://docs.datadoghq.com/security/sensitive_data_scanner/setup/telemetry_data/): scanner scopes, permissions, and configs.
- [Security Access Control](https://docs.datadoghq.com/security/access_control/): permissions on security resources and data.

Save goals, scopes, configurations, and evidence for each layer. System security capabilities and telemetry protection policies must be coordinated, assigned clear owners, and verified by real results.
