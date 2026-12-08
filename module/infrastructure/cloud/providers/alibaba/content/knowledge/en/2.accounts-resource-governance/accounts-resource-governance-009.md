# Cloud Config and Resource Configuration Evaluation on Alibaba Cloud

A system deployed on **Alibaba Cloud** may operate properly at launch yet gradually accumulate configuration drift: security groups get unexpected open ports, ECS lacks deletion protection, OSS buckets permit overly broad access, or resources lack tags for cost allocation. Manually checking each console screen becomes unsustainable as resources, regions, and accounts grow.

**Cloud Config** is a service for resource inventory and configuration evaluation. It records configuration states for supported resource types, tracks changes, and applies **rules** to determine whether resources meet defined requirements.

This lesson belongs to the **Accounts and Resource Governance** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. Along the journey of building and operating applications on Alibaba Cloud—from accounts, RAM, VPC, ECS, OSS, and databases to containers, serverless, and event integration—Cloud Config helps establish configuration control baselines, identify drift, monitor continuously, and supply data for auditing and cost governance.

## 1. Learning Outcomes

After this lesson, you can:

1. Explain what Cloud Config collects and distinguish **configuration history**, **rule**, **evaluation**, and **compliance result**.
2. Choose the right **monitoring scope**, **rule type**, **trigger**, **effective scope**, and **evaluation parameters** for a specific governance requirement.
3. Interpret `Compliant`, `Non-compliant`, `Not Applicable`, and `Ignored` results; determine root causes and how to re-evaluate.
4. Set up baseline rules for ECS, OSS, and tags; scale to **compliance packages** and **account groups** for multi-account governance.
5. Design a drift response workflow: alerting, recording exceptions, controlled remediation, verification, and reporting.
6. Recognize limits regarding supported resource types, observation latency, access permissions, and costs of integrated services.

## 2. Where Does Cloud Config Fit in Governance Architecture?

Cloud Config can be pictured as a **detect → evaluate → remediate → verify** loop:

```mermaid
flowchart TD
    A["ECS · VPC · OSS · RDS · other resources"] --> B["Cloud Config: monitor supported configurations"]
    B --> C["Resource inventory + configuration history"]
    C --> D["Rule / compliance package"]
    D --> E{"Evaluation result"}
    E -->|Compliant| F["Record compliant status"]
    E -->|Non-compliant| G["Investigate, notify, assign owner"]
    E -->|Not Applicable / Ignored| H["Review scope or exception"]
    G --> I["Remediate via controlled change"]
    I --> J["Re-evaluate"]
    J --> E
    E --> K["Reports and audit data"]
```

Cloud Config participates in **configuration governance**, but does not replace the following control layers:

| Tool/layer | Primary question | Typical role |
| --- | --- | --- |
| **RAM** | Who is allowed to perform which action? | Authentication, principal and resource authorization |
| **Cloud Config** | Does the current resource configuration meet standards? | Inventory, config history, rule evaluation, remediation |
| **ActionTrail** | Who called which API and when? | Activity audit trail and change investigation |
| **CloudMonitor** | How are resources and applications performing? | Metrics, alerts, events |
| **Security Center / security tools** | Are there vulnerabilities or suspicious activities? | Security detection and protection per product capabilities |
| **Terraform / IaC / CI** | How is infrastructure declared and deployed? | Define desired config, peer review, and reproducible changes |

For example: a rule reports that a production ECS instance lacks **deletion protection**. Cloud Config identifies the **non-compliant state**; ActionTrail helps trace the related operations; the operations team remediates through an approved change; Cloud Config re-evaluates to verify the new state.

### Objects to Distinguish

| Concept | Meaning | Example |
| --- | --- | --- |
| **Resource** | Inventoried Alibaba Cloud object | An ECS instance with its own `InstanceId` |
| **Resource type** | Category of monitored object | ECS Instance, OSS Bucket |
| **Configuration item** | Service configuration data collected for a resource | Region, status, tags, network attributes |
| **Monitoring scope** | Which *types* of resources Cloud Config monitors | All supported types or a custom subset |
| **Rule** | Condition determining compliant/non-compliant status | ECS has deletion protection enabled |
| **Trigger** | Condition launching evaluation | Configuration change, periodic schedule, manual re-evaluation |
| **Effective scope** | Subset of resources to which the rule applies | ECS in a specific region or carrying a matching tag |
| **Evaluation result** | Rule outcome for a resource | `Compliant` or `Non-compliant` |
| **Compliance package** | Set of rules serving one objective | Production ECS baseline |
| **Account group** | Collection of member accounts in Resource Directory | Production account group |

**Key point:** A resource can pass one rule while violating another. Any **single evaluation** result must always be read together with its *rule*, *resource ID*, *account/region*, *evaluation timestamp*, and *effective scope*.

## 3. Enabling the Service and Setting Monitoring Scope

### 3.1 Initial Prerequisites

To practice in a lab account:

- Access to Alibaba Cloud Console and appropriate permissions to enable/view Cloud Config and create/manage rules.
- At least one Cloud Config–supported resource, such as an ECS instance or OSS bucket in the lab account.
- A concrete set of control requirements; for instance: ECS needs the `environment` tag, production ECS must have deletion protection enabled, OSS buckets must prohibit public write.
- Someone responsible for handling drift and permissions to modify the corresponding resources during remediation.

Go to the **Cloud Config Console** and activate the service (`Enable Now` when prompted). According to Alibaba Cloud documentation, activation creates the service-linked role **`AliyunServiceRoleForConfig`**, allowing the service to read resource configurations. Initial resource discovery may take **2–10 minutes**.

The service-linked role for Cloud Config may hold permissions needed to deliver data to OSS, Simple Log Service, or SMQ/MNS when you enable delivery. Permission to **read configurations** for monitoring does not mean Cloud Config arbitrarily edits infrastructure; remediation is a separate workflow with its own permissions and settings.

### 3.2 Monitoring Scope: Monitoring *Resource Types*

Cloud Config supports two scope selection options:

| Configuration option | Effect | When to use |
| --- | --- | --- |
| **All Supported Resource Types** | Monitors all currently supported resource types; newly supported types can be added automatically | Establishing inventory baseline; wanting broad visibility |
| **Custom Resource Types** | Monitors only selected types | Pilot phase with controlled scope |

**Do not confuse monitoring scope with a rule's effective scope.** Monitoring scope decides which resource types have configuration data collected. Effective scope decides which specific resources among those available a rule evaluates—such as production ECS only.

If a resource type is removed from the monitoring scope, Cloud Config stops recording changes for that type while unmonitored. Historical data already saved remains, but the gap cannot be treated as proof that configurations did not change. When re-added, the service resumes tracking from that point forward.

### 3.3 Data Limits and Latency

Cloud Config tracks only **supported services and resource types**; not seeing a resource is insufficient proof that the resource does not exist. Furthermore:

- History begins when Cloud Config starts monitoring a resource; it does not retroactively reconstruct configurations from before activation.
- Cloud Config documentation specifies a change detection interval of **around 10 minutes**. A value that changes and reverts within the same cycle may not be captured.
- Scheduled rules may not yet have run after you modify a resource; change-triggered rules also depend on the change being ingested. When immediate verification is needed, run **Re-evaluate** on an `Active` rule.
- Cloud Config results are point-in-time evaluation snapshots; controls requiring instantaneous blocking need direct protection via RAM, networking, service policies, and appropriate real-time alerts.

Thus, Cloud Config is valuable for **continuous configuration monitoring and auditing**, rather than serving as a firewall or pre-execution blocker of invalid actions.

## 4. How Do Rules Work?

A rule asks: **"For resource type X, does attribute Y satisfy condition Z?"** A rule has a name, logic source, parameters, risk level, trigger, and effective scope.

Internal requirement example:

> "Every ECS instance tagged `environment=prod` must have deletion protection enabled."

We must clarify:

1. **Resource type:** ECS Instance.
2. **Evaluation condition:** Whether deletion protection is enabled.
3. **Effective scope:** Production ECS only (e.g., based on consistent tagging).
4. **Trigger:** Evaluate on configuration change or schedule, depending on template support and observation goals.
5. **Output:** Compliance status of each instance.
6. **Action:** Notify owner, update configuration per change workflow, and re-evaluate.

### 4.1 Three Ways to Build Rules

| Approach | Content | Usage example |
| --- | --- | --- |
| **Managed rule / Rule template** | Alibaba Cloud provides pre-built check logic; you configure parameters and scope | Required tags check, ECS deletion protection, OSS bucket public write |
| **Custom conditional rule** | Define attribute + operator + expected value via UI without writing Function Compute | Require a resource attribute to match a specified value |
| **Custom function rule** | Use Function Compute to execute custom check logic | Multi-condition rules or logic unsupported by templates/conditions |

Not every attribute is available for custom conditional rules, and not all resource types offer identical capabilities. For custom function rules, handle missing fields, large payloads, configuration read permissions, and returning evaluation results in the exact Cloud Config protocol. Check current documentation before deploying custom logic to production.

Several managed rules available for reference in the rule library:

- `required-tags`: checks declared tag requirements; configure parameters per the provided template.
- `ecs-instance-deletion-protection-enabled`: checks ECS deletion protection.
- `oss-bucket-public-write-prohibited`: checks that a bucket prohibits public write.
- `ecs-running-instance-no-public-ip`: checks running ECS instances with public IPv4 addresses.

Exact rule names, parameters, and conditions must be confirmed in the **Rule template list** inside your active account. Never guess that a rule checks all tag keys, all ECS states, or all OSS access modes.

### 4.2 Triggers and Effective Scope

**Trigger** answers "when to evaluate?", while **effective scope** answers "who to evaluate?".

| Trigger | Mechanism | Suitable scenarios |
| --- | --- | --- |
| **Configuration Change** | Evaluates when Cloud Config detects relevant configuration changes | Detect drift in monitored attributes |
| **Periodic** | Runs on a configured interval | Periodic checks even when no change was detected |
| **Manual Re-evaluate** | Operator reruns the rule on demand | Verify after remediation or rule updates |

A built-in rule can be scoped by **resource type, excluded resource IDs, region, resource group, or tags** depending on the rule's capabilities. Setting scope too narrow misses resources; setting it too wide may apply policies to unready environments.

For example, if a rule applies only to ECS instances tagged `environment=prod`, then **an ECS instance missing the `environment` tag may fall outside that rule's scope**. Therefore, maintain a *separate rule checking required tags across all ECS instances* before using tags to scope production-only rules.

### 4.3 Compliance Results

| Status | Practical meaning | Action |
| --- | --- | --- |
| **Compliant** | Resource satisfies the evaluated rule conditions | Continue monitoring future evaluations |
| **Non-compliant** | Resource fails the conditions | Inspect details, confirm impact, remediate or log an exception |
| **Not Applicable** | Condition/rule does not apply to the specific resource | Review resource type, scope, and template interpretation |
| **Ignored** | Result was deliberately ignored by an operator | Verify who approved the exception, rationale, and expiration |

**`Ignored` does not mean the resource was fixed or became `Compliant`.** Do not lump `Not Applicable` and `Ignored` into compliant counts in internal reporting.

Under **Rules → select rule → Result**, you can view evaluation counts and lists. On the resource page **Resources → Global Resources → select resource**, inspect core attributes, change history, and the **Compliance Timeline** to review checks over time.

## 5. Designing a Configuration Policy Suite for an Application

Suppose an enterprise has an `orders` platform using **VPC, ECS, OSS, and RDS**. The system has `dev` and `prod` environments; security requires limiting public exposure, while operations needs to prevent accidental deletion and track costs by team.

Start with a **control matrix**: turn business requirements into machine-evaluable conditions with owners and handling procedures.

| Internal ID | Control | Suggested scope | Priority | Implementation |
| --- | --- | --- | --- | --- |
| `GOV-001` | ECS must carry `environment` tag | All governed ECS | Medium | Managed rule `required-tags`, appropriate parameters |
| `GOV-002` | Production ECS enables deletion protection | Production ECS | High | Managed rule `ecs-instance-deletion-protection-enabled` |
| `SEC-001` | OSS buckets prohibit public write | System OSS buckets | Critical | Managed rule `oss-bucket-public-write-prohibited` |
| `NET-001` | Running ECS avoids direct public IPv4 unless approved exception | Prod backend ECS fleet | High | Rule `ecs-running-instance-no-public-ip` paired with load balancer design |
| `GOV-003` | Resources carry `cost_center` tag for billing reconciliation | Tag-checkable resource types | Medium | Appropriate rules per resource type |
| `OPS-001` | Resources meet org backup/HA standards | RDS or related supported resource types | High | Choose matching template; if unavailable, use custom condition/function |

*The table is an internal design proposal*, not a default Alibaba Cloud policy. Review each managed rule, regional support, and actual attribute list before deploying. Complex controls may require multiple rules instead of a single rule.

### 5.1 Policy and Check Configuration Are Two Different Layers

Example internal standard stored in documentation or Git:

```yaml
# Internal specification example, NOT a Cloud Config API schema.
baseline: orders-prod
ownerTeam: platform
resources:
  ecs:
    requiredTags:
      - environment
      - project
      - cost_center
    deletionProtection: enabled
    publicIpPolicy: restricted
  oss:
    publicWrite: prohibited
  database:
    backupPolicy: approved-policy
response:
  critical:
    notify: security-oncall
    remediation: require-change-review
  medium:
    notify: resource-owner
    remediation: fix-in-next-approved-window
```

From this specification, operations maps requirements to **actual rules**, parameters, effective scopes, and exception lists. This approach helps auditors understand the original intent without locking into one template's naming.

### 5.2 Standardizing Tags and Account Relationships

To reduce risk of mis-scoping checks, standardize tags such as:

```text
environment = dev | stg | prod
project     = orders
owner_team  = platform
cost_center = commerce
managed_by  = terraform | manual
```

Tags assist filtering and cost allocation per enterprise processes; **tags are not RAM permissions**. Untagged resources must be flagged by required-tag rules and handled as part of governance. Across multiple accounts, retain account ID and region when exporting reports to distinguish identically named resources.

## 6. Console Practice: Evaluating ECS by Tag and Deletion Protection

Practice should take place in a **lab account** using test ECS instances whose tags and control attributes can be modified safely. You may stop at **viewing results** if the account restricts resource modifications.

### Step 1. Inventory Resources

1. Go to **Cloud Config → Resources → Global Resources**.
2. Search for ECS instances by ID or filter by resource type and region.
3. Record `account`, `resource ID`, `region`, existing tags, creation time, and resource state.
4. Open ECS details to inspect **Core configuration information** and configuration history.

Example learner tracking table:

| Account | Region | Resource ID | `environment` tag | Deletion protection |
| --- | --- | --- | --- | --- |
| `lab-orders` | `ap-southeast-1` | `<instance-id-1>` | `prod` | Enabled |
| `lab-orders` | `ap-southeast-1` | `<instance-id-2>` | Missing | Disabled |

Values `<instance-id-*>` are **placeholders**, not real existing resource IDs. Deletion protection is the attribute you observe on ECS and cross-check against the corresponding rule.

### Step 2. Create a Required-Tag Rule

1. Go to **Compliance & Audit → Rules → Create Rule**.
2. Select **Based on managed rule**.
3. Search for `required-tags` and read its description, supported resource types, and template parameters.
4. Configure one tag condition to check, such as key `environment`; if the template requires values, choose per policy and matching check mode.
5. Select resource type **ECS Instance**; keep scope wide enough so untagged resources are still evaluated.
6. Give the rule an easily searchable name, such as `orders-ecs-required-environment`, and choose appropriate risk level and trigger.
7. Review the confirmation screen and create the rule.

Do not assume `required-tags` checks multiple keys simultaneously by default. If the template and parameters check one key/value pair at a time, create additional rules for `project` and `cost_center` or use another supported checking mechanism.

### Step 3. Read Initial Results

On the rule page, open the **Result** tab. For the hypothetical example:

- `<instance-id-1>` has a valid tag → expected `Compliant`.
- `<instance-id-2>` lacks the required tag → expected `Non-compliant`.
- If a resource shows `Not Applicable`, inspect resource type or applicability conditions rather than assuming a violation.

Actual outcomes depend on **exact parameters and scope**, resource state, ingestion latency, and whether the rule has run yet.

### Step 4. Remediate and Re-Evaluate

1. Open the non-compliant ECS resource in the ECS console.
2. Add or update the `environment` tag using the company's allowed value list.
3. Return to the rule in Cloud Config and run **Re-evaluate**, provided the rule is `Active`.
4. Check the updated outcome and open the **Compliance Timeline** to verify the evaluation timestamp.

Example **team-designed** operational log entry (not Cloud Config API JSON):

```json
{
  "policyId": "GOV-001",
  "ruleName": "orders-ecs-required-environment",
  "accountAlias": "lab-orders",
  "regionId": "ap-southeast-1",
  "resourceId": "<instance-id-2>",
  "before": "Non-compliant",
  "after": "Compliant",
  "changeTicket": "LAB-CHANGE-014",
  "verifiedBy": "platform"
}
```

For **`ecs-instance-deletion-protection-enabled`**, follow the same pattern to evaluate ECS. Do not blindly turn on deletion protection for all resources if project lifecycles include test machines needing frequent release; define the effective scope first.

### Step 5. Distinguish Three Scenarios

| Situation | Proper handling |
| --- | --- |
| ECS lacks a tag after creation | Fix the tag and re-evaluate |
| ECS already has the tag, yet rule result is stale | Check rule `Active` state, trigger, last evaluation time, and run `Re-evaluate` |
| Similarly named ECS does not appear in Cloud Config | Check account, region, resource ID, supported resource type, monitoring scope, and sync delay |

## 7. Compliance Packages: Governing a Suite of Controls

Once you have multiple rules, group them into a **compliance package** targeting a common goal—for example, `orders-prod-baseline` combining tag checks, ECS deletion protection, and OSS policies. Cloud Config offers built-in **compliance package templates**; you can also bundle selected rules.

Workflow:

1. Identify risks to control and relevant resource types.
2. Create a compliance package from a suitable template or choose a set of rules.
3. Verify each rule's parameters, effective scope, and risk level before applying.
4. Check **Rule Result** to see which rules have non-compliant resources.
5. Check **Resource Result** to see which resources violate which rules.
6. In multi-account mode, also check **Member Result** to locate accounts with drift.
7. Record remediation owners, exceptions, and verification timestamps.

Cloud Config documentation states a new package runs an initial evaluation; subsequent runs depend on each rule's trigger or manual re-evaluation requests. Creating a compliance package **does not guarantee all resources are compliant**, rather it establishes systematic tracking.

### Measuring Compliance Rate Without Skewing Numbers

A simple metric for **one rule at one reporting point**:

```text
Compliance rate = compliant / (compliant + non-compliant) × 100%
```

Example: 18 compliant resources, 2 non-compliant, 3 `Not Applicable`, 1 `Ignored`. The rate under this formula is **18 / 20 = 90%**. Report the 3 not-applicable and 1 ignored resources **separately**, as they fall outside this chosen denominator.

Do not use cumulative `Total resources evaluated` over time as the denominator for "current resource count," because cumulative stats on rule pages may include released resources. When aggregating multiple rules, avoid summing violation counts as "unique resource count" since one resource can fail multiple rules.

## 8. Multi-Account Governance Using Account Groups

For large-scale production applications, resources may span multiple Alibaba Cloud accounts. Cloud Config supports **account groups** sourced from **Resource Directory** so administrators or delegated administrators can view data and apply baselines across multiple members.

```mermaid
flowchart TB
    RD["Resource Directory"] --> M["Management / Delegated Administrator"]
    M --> AG["Cloud Config Account Group: production"]
    AG --> A["Account: orders-prod"]
    AG --> B["Account: payments-prod"]
    AG --> C["Account: shared-services"]
    AG --> Rules["Group compliance packages / rules"]
    Rules --> Results["Results by rule, resource, member"]
```

**Account groups** differ from **resource groups**:

- **Account group** gathers multiple member accounts for centralized Cloud Config governance.
- **Resource group** organizes resources within an Alibaba Cloud governance scope inside an account.
- **Tags** describe resource attributes and can participate in effective scope filtering.

According to Cloud Config documentation, you can create account groups containing all members, custom member lists, or members organized by Resource Directory folders. Members in a custom group **are not added automatically** merely because a new account joins the organization; synchronize membership lists per group type.

In multi-account mode, rules or compliance packages created inside an account group can apply to member account resources. Before applying, align on organization-wide baselines and verify administrators hold proper permissions/delegation.

Some organizations should use separate `prod` and `nonprod` account groups to apply **stricter baselines and different exception lifecycles**, while sharing foundational rules for tagging and access security.

## 9. Handling Drift: Alerting, Exceptions, Remediation

### 9.1 From Result to Action

For a `Non-compliant` finding, collect at minimum:

- Account ID/alias, region, resource type, resource ID.
- Rule ID/name, parameters, and effective scope at check time.
- Current status, evaluation timestamp, relevant configuration, and failure reason.
- Impact severity, resource owner, change ticket info, and remediation deadline.
- Post-fix result, verifier, and re-evaluation evidence.

Cloud Config lets you view **configuration history** and **compliance timelines**. When needing to know who made a change, correlate related events in **ActionTrail**; when needing alerts, configure delivery/CloudMonitor channels per product capabilities.

### 9.2 Automated or Manual Remediation

Cloud Config supports two primary remediation approaches:

| Mechanism | Related technology | Best suited for |
| --- | --- | --- |
| **Template remediation** | **Operation Orchestration Service (OOS)**, available for certain supported rule templates | Standardized config fixes with few conditional branches |
| **Custom remediation** | **Function Compute**, team-implemented logic | Custom remediation workflows needing business-rule checks |

Remediation can be configured to execute automatically under conditions. **Enabling auto-remediation is an actual infrastructure-changing decision**: for example, resetting a bucket ACL to `Private` can break a system intentionally serving public assets; stopping an ECS with a public IP can cause an outage.

Safe rollout approach for learning environments and moving to production:

1. Enable rules in **observe-and-record** mode and verify results.
2. Test remediation in lab/staging on test resources.
3. Explicitly define execution conditions, idempotency on repeated runs, least-privilege RAM permissions, and rollback procedures.
4. Define which rules may auto-remediate and which require change approval before running.
5. Monitor remediation execution outcomes, re-evaluate, and detect recurring drift.

Some remediation templates exist only for **specific built-in rules**; never assume every rule supports OOS or identical fix actions.

### 9.3 Managing `Ignored` Exceptions

There may be approved exceptions, such as an ECS in a temporary drill environment requiring non-standard settings. For such exceptions, document clearly:

```yaml
# Internal exception ticket, NOT an API request.
exceptionId: EXC-2026-014
resourceId: <instance-id>
ruleName: ecs-running-instance-no-public-ip
reason: "Temporary public IP for drill environment"
ownerTeam: platform
approvedBy: security-lead
expiresAt: "2026-12-31"
followUp: "Remove public IP and re-evaluate rule"
```

Cloud Config provides **Ignore Evaluation Result** and API support for setting ignore expiration dates in supported cases. Monitor expiration dates and exception policies so permanent `Ignored` entries do not mask unsafe configurations. During re-evaluation, ignored resources may **be skipped by default** unless you choose the option to include them or restore results beforehand.

## 10. Data Delivery, Alerts, and Costs

Cloud Config can forward configuration data, change history, and non-compliance events to integrated services, depending on delivery type:

| Destination | Used for | Prerequisites |
| --- | --- | --- |
| **Simple Log Service (SLS)** | Query, analyze, and correlate history/events | Logstore, write permissions, retention, storage/query estimates |
| **Object Storage Service (OSS)** | Store snapshots or audit evidence | Suitable bucket, data protection policy, lifecycle, and retention |
| **Simple Message Queue (formerly MNS)** | Push events into automated handlers | Topic, subscribers, duplicate-event idempotency |
| **CloudMonitor event alert** | Notify when non-compliance events reach CloudMonitor | Enable non-compliance event delivery and configure alert rules |

Enabling every delivery target is not mandatory. Depending on needs, teams may rely solely on the Cloud Config dashboard; add delivery channels when centralized auditing or automated ticketing is required.

**Costs:** Alibaba Cloud documentation (updated June 2026) notes Cloud Config itself is free during **public preview** for eligible accounts. However, companion services such as Function Compute, SLS, OSS, or MNS have their own billing models. Because commercial terms may change, consult current **Billing** documentation before budgeting production.

A governance dashboard can track metrics such as:

- Number of monitored resources by account, region, and resource type.
- Number of `Active` rules and rules without evaluation data yet.
- Number of `Non-compliant` resources by risk level, owner, and finding age.
- Number of `Ignored` exceptions nearing expiration.
- Mean time from detection to remediation and re-evaluation.
- SLS/OSS/Function Compute usage supporting auditing and remediation.

## 11. Common Issues and Analysis

| Symptom | Causes to check | Action |
| --- | --- | --- |
| An ECS/RDS/OSS is missing in Global Resources | Not activated, still syncing, wrong account, unsupported resource type, or outside monitoring scope | Check account/region/ID and supported type list; check sync timing |
| Resource appears, yet has no evaluation result | Rule hasn't run, `Inactive`, outside scope, or trigger hasn't fired | Check rule status, effective scope, run `Re-evaluate` |
| Rule reports `Not Applicable` unexpectedly | Resource type or rule applicability condition doesn't match | Re-read template description and applicability scope |
| ECS lacks tag, yet production rule didn't flag it | Rule only evaluates resources already tagged `environment=prod` | Add a broader required-tag rule |
| Tag was fixed, yet result remains stale | No new evaluation ran or viewing cached/old timeline | Check evaluation timestamp and re-run rule |
| An `Ignored` resource did not update | Re-evaluate skips ignored resources by default | Restore result or choose to re-evaluate ignored resources too |
| Account group report misses an account | Wrong group, custom group missing newly added member, insufficient admin rights | Check Resource Directory and account group membership |
| Remediation disrupted an application | Fix action altered a configuration the app depended on | Halt automation, restore per runbook, review rule and scope |
| Compliance rate looks artificially high | Counting `Not Applicable`/`Ignored` as compliant, or rules missing scope | Redefine denominator and report statuses separately |
| Log costs jumped after enabling Cloud Config | Delivery to SLS/OSS/MNS or custom Function Compute incurred usage | Check retention, event filters, invocation counts, and service pricing |

Suggested investigation sequence:

```text
Does the resource exist?
  -> Right account, region, and ID?
  -> Resource type supported by Cloud Config and in monitoring scope?
  -> Rule Active, right resource type and effective scope?
  -> Did trigger fire or was Re-evaluate run?
  -> What timestamp is the latest result from?
  -> If Non-compliant: root cause, impact, and accountable owner?
  -> Remediate / log exception -> re-evaluate -> archive evidence.
```

## 12. Scenario Practice Exercise

**Context:** A company runs `orders` in Singapore with application ECS instances, OSS storing documents, and RDS storing data. Accounts `prod` and `dev` belong to the same Resource Directory. Internal policy requires:

- ECS must have `environment` and `cost_center` tags.
- Production ECS must enable deletion protection.
- OSS must not allow public write.
- Critical findings must reach the security team for handling.
- Monthly metrics must report compliance rate and exception status.

**Requirements:**

1. Diagram the Cloud Config flow from resource type monitoring through rule evaluation, alerting, remediation, and re-evaluation. Indicate where RAM and ActionTrail are used.
2. Select an appropriate monitoring scope; explain the consequence if ECS is excluded from monitoring scope for one week.
3. Define at least **three rules** specifying name, resource type, effective scope, trigger, risk level, and handler. Explain how to catch ECS instances **missing** the `environment` tag.
4. Propose an account group and compliance package structure to aggregate `prod` without accidentally applying production baselines to `dev`.
5. Read the hypothetical result table below and compute the compliance rate using the lesson formula:

   | Rule | Compliant | Non-compliant | Not Applicable | Ignored |
   | --- | ---: | ---: | ---: | ---: |
   | `ecs-instance-deletion-protection-enabled` | 14 | 4 | 2 | 1 |

6. For a `Non-compliant` OSS bucket, describe the investigation workflow before changing the ACL; state when change approval is required and what evidence must be saved.
7. Draft a monthly alerting and reporting plan, noting which integrated services may incur charges.

**Check hint for question 5:** The rate under the defined formula is `14 / (14 + 4) × 100% ≈ 77.8%`. Report **2 Not Applicable** and **1 Ignored** separately; do not conclude that every resource in the system was evaluated.

**Completion criteria:** Explains boundary between resource config and evaluation results; chooses right rule scope; does not hide untagged resources; distinguishes alerting from remediation; manages time-bound exceptions; includes post-fix re-verification workflow.

## Official Reference Documentation

The links below are Alibaba Cloud documentation for verifying features and hands-on steps; console steps or support capabilities may vary by service version.

1. [What is Cloud Config?](https://www.alibabacloud.com/help/en/cloud-config/latest/what-is-cloud-config) — goals, architecture, observation limits, and integrations.
2. [Activate Cloud Config](https://www.alibabacloud.com/help/en/cloud-config/latest/activate-the-configuration-audit-service) and [AliyunServiceRoleForConfig](https://www.alibabacloud.com/help/en/cloud-config/latest/manage-the-service-linked-role-for-cloud-config) — activation and service permissions.
3. [Monitoring scope overview](https://www.alibabacloud.com/help/en/cloud-config/latest/monitoring-scope-overview) — resource type scope and history when monitoring stops.
4. [Definition and execution of rules](https://www.alibabacloud.com/help/en/cloud-config/latest/rule-definition-and-implementation) — rules, triggers, and results.
5. [Create a rule based on a managed rule](https://www.alibabacloud.com/help/en/cloud-config/latest/create-a-rule-based-on-a-managed-rule), [Custom conditional rules](https://www.alibabacloud.com/help/en/cloud-config/latest/custom-rules-based-on-conditions), and [Custom function rules](https://www.alibabacloud.com/help/en/cloud-config/latest/custom-rule-functions) — three ways to configure rules.
6. [View the compliance evaluation results](https://www.alibabacloud.com/help/en/cloud-config/latest/view-the-compliance-evaluation-results) and [Run an on-demand evaluation](https://www.alibabacloud.com/help/en/cloud-config/latest/manually-re-evaluate-resources) — viewing status and re-evaluating.
7. [View the compliance timeline](https://www.alibabacloud.com/help/en/cloud-config/latest/global-resources-view-the-compliance-timeline-of-a-resource) — reading evaluation history.
8. [Create a compliance package](https://www.alibabacloud.com/help/en/cloud-config/latest/create-a-compliance-package) and [Create an account group](https://www.alibabacloud.com/help/en/cloud-config/latest/create-an-account-group) — applying baselines and multi-account governance.
9. [Remediation overview](https://www.alibabacloud.com/help/en/cloud-config/latest/remediation-settings-overview) — OOS, Function Compute, and outage-avoidance notes.
10. [Compliance Report](https://www.alibabacloud.com/help/en/cloud-config/latest/compliance-report), [CloudMonitor non-compliance alerts](https://www.alibabacloud.com/help/en/cloud-config/latest/419303), and [Cloud Config Billing](https://www.alibabacloud.com/help/en/cloud-config/latest/billings-methods) — reports, alerts, and pricing.
