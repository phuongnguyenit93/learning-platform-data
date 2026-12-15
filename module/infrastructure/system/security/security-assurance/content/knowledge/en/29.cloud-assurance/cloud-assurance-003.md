# Cloud Account: Governance Boundary and Evidence for Cloud Security Assurance

In **SECURITY_SECURITY_ASSURANCE**, the goal is to build an **evidence-based** way to assess that a system meets its security objectives: from risk analysis, requirements, and security controls to testing, auditing, finding remediation, and continuous assurance across development and operations. A **cloud account** is a critical object in that process. Without knowing which cloud accounts exist, who is accountable, how administrative privileges are granted, and how logs are protected, an organization struggles to prove that security controls are genuinely effective.

## Learning Objectives

After this lesson, learners can:

1. Explain what a cloud account is and distinguish a resource-governance account from a user or application identity.
2. Identify corresponding governance boundaries in AWS, Microsoft Azure, and Google Cloud; understand why they are not strictly equivalent.
3. Design a cloud account lifecycle with appropriate owners, environment segmentation, policies, and access permissions.
4. Build assurance criteria, collect evidence, and verify through technical testing rather than relying solely on configuration claims.
5. Detect and remediate common deviations such as unowned accounts, overly persistent administrative privileges, or missing logs.

## 1. What Is a Cloud Account?

A **cloud account** is a logical scope that a customer uses to manage part or all of their resources and controls on a cloud platform. Depending on the provider, that scope may be tied to contracts, billing, identities, policies, quotas, resources, or all of the above.

A cloud account typically contains or is linked to:

- **Resources:** virtual machines, databases, networks, buckets, encryption keys, application services.
- **Access permissions:** users, groups, roles, workload identities, cross-account trust relationships.
- **Governance policies:** deployment restrictions, allowed regions, security policies, and tagging rules.
- **Logs and monitoring signals:** administrative actions, resource access, threat detection events, and configuration changes.
- **Operational responsibilities:** business owner, operations team, security team, cost management, and incident response procedures.

**A cloud account is not synonymous with an individual login account.** An engineer can use the same corporate identity to access multiple cloud accounts; conversely, a single cloud account can be used by many people and workloads through different roles.

### 1.1. Differences Across Providers

| Provider | Boundary of interest | Related organization/governance level | Assessment notes |
|---|---|---|---|
| **AWS** | AWS account | AWS Organizations, organizational unit (OU), management account, member account | An AWS account is a critical boundary for resources, IAM, and billing; a service control policy (SCP) sets permission limits at the organization level. |
| **Microsoft Azure** | Subscription, resource group | Microsoft Entra tenant, management group | A subscription is a key governance and billing scope; identities and certain shared configurations reside in the tenant, so separating subscriptions does not necessarily isolate the identity plane completely. |
| **Google Cloud** | Project | Organization, folder, billing account | A project is the fundamental scope for resources, APIs, and many IAM permissions; a single billing account can pay for multiple projects. |

The units above are **similar in governance role**, but they are not identical entities. When designing controls or writing multi-cloud assurance reports, you must specify the exact object type under assessment: AWS account, Azure subscription/tenant, or Google Cloud project/organization.

For example, checking that "all accounts record administrative actions" is an organization-level requirement. The implementation and technical evidence will differ: AWS CloudTrail, Azure Activity Log, and Google Cloud Audit Logs have different scopes, event types, retention policies, and log export mechanisms.

### 1.2. A Cloud Account Is a Boundary, Not an Absolute Shield

Separating resources into multiple cloud accounts helps:

- Isolate permissions and limit blast radius when an account or workload is compromised.
- Apply different policies for production, staging, development, and sandbox environments.
- Separate governance, operations, audit, and billing authorities.
- Clarify who is responsible for configurations, data, and costs.

However, **a separate account does not automatically create a secure system**. Organization-level administrative permissions, federated identities, network connections, encryption keys, CI/CD systems, or data-sharing mechanisms can still connect accounts together. Assurance must verify those interconnecting paths.

## 2. Role of the Cloud Account in the Shared Responsibility Model

Cloud providers are responsible for the infrastructure and service components within the scope they manage. Customers remain responsible for configurations, identities, permissions, data, and service usage within their own scope of responsibility. Boundaries vary across IaaS, PaaS, SaaS, and specific products.

For instance, a provider may protect hardware and service control infrastructure, but cannot automatically confirm that a project team has:

- Assigned the right owner for a subscription or project.
- Applied least-privilege permissions for deployment roles.
- Enabled and forwarded all required log categories to protected storage.
- Removed long-lived access keys.
- Revoked permissions when an employee transfers departments.

Therefore, the subject of assurance is not just the cloud account itself, but also **how the organization controls the account and the evidence showing those controls are operating**.

## 3. Designing Account Structure and Environment Segmentation

An architecture typically separates accounts used for organization administration, log storage, security tooling, and application runtime environments. The diagram below illustrates organizing by responsibility scopes without imposing an identical structure across all providers:

~~~mermaid
flowchart TB
    ORG["Organization / tenant level"] --> GOV["Policy and identity governance"]
    ORG --> LOG["Centralized log storage space"]
    ORG --> SEC["Monitoring and security services"]
    ORG --> PROD["Production account / subscription / project"]
    ORG --> NONPROD["Non-production account / subscription / project"]
    PROD --> APP1["Payment workloads"]
    PROD --> APP2["Customer workloads"]
    NONPROD --> TEST["Dev, test, sandbox"]
    APP1 -. "Security events" .-> LOG
    APP2 -. "Security events" .-> LOG
    TEST -. "Security events" .-> LOG
    LOG --> SEC
~~~

The purpose of this model is to avoid concentrating too many privileges in one scope and to protect evidence independence. For example, an operator managing production workloads should not inherently have permission to delete historical logs in the audit team's storage location.

**Design principles:**

1. **Separate by risk level:** production, non-production, test environments with real data, and regulated systems may require independent scopes.
2. **Separate administrative authorities:** application deployment permissions should not implicitly include modifying organization policies or deleting log stores.
3. **Separate control functions:** auditing, threat detection, and evidence storage should have dedicated permissions and protections.
4. **Govern from above:** apply guardrails at the organization, management group, or folder level where appropriate; verify inheritance down to accounts.
5. **Restrict cross-boundary sharing:** cross-account roles, network links, and data-transfer paths must have a purpose, an owner, and a risk assessment.
6. **Track accounts outside the standard structure:** an account opened individually by a person may not receive centralized policies and logging; an additional reconciliation process is required.

With AWS, special protection is needed for the **management account** because it holds organization-wide administrative privileges; an SCP applied to member accounts does not place equivalent restrictions on the management account. With Azure, both tenant-level and subscription-level permissions must be examined. With Google Cloud, permissions at the organization/folder level and subordinate projects must be inspected.

## 4. Cloud Account Lifecycle

Effective assurance starts before an account is created and continues until no related data, permissions, or retention obligations remain.

| Phase | Required actions | Evidence to retain |
|---|---|---|
| **Proposal** | State purpose, environment/data classification, identify owner and risk level | Account creation request, approvals, risk assessment |
| **Provisioning** | Create via standard workflow, place in organization structure, attach baseline, integrate identity and logging | Provisioning trail, initial configuration, baseline check results |
| **Operation** | Manage permissions, logs, events, and drift; inventory resources; review exceptions | API data, change events, check history, tickets |
| **Change** | Review upon changes to owner, data type, environment, connectivity, or special privileges | Change request, impact assessment, post-change verification |
| **Decommissioning** | Lock permissions, handle data and keys, finalize costs, preserve logs per retention period, close scope | Closure record, data retention/deletion confirmation, final verification results |

**Scenario:** a sandbox originally created for API testing only holds dummy data. Later, the development team copies customer data into it to reproduce a bug. Without a step to reassess data classification and access permissions, the sandbox has shifted to a higher risk tier while old guardrails remain unchanged.

### 4.1. Minimum Account Profile

Each account must have an inventory record linked to the real provider-issued ID, with enough fields to trace accountability and reconcile policies. Illustrative example:

~~~yaml
provider: aws
account_id: "111122223333"        # Hypothetical ID, used as an example
name: "payments-production"
environment: production
business_service: "payments-api"
business_owner: "payments-product"
technical_owner: "platform-team"
security_contact: "secops-team"
data_classification: restricted
organization_unit: production
approved_regions:
  - ap-southeast-1
baseline_version: "cloud-account-baseline-v3"
lifecycle_status: active
exception_ids: []
~~~

The account ID should be stored as a string because it is an **identifier**, not a quantity for calculation. The inventory must have a mechanism to synchronize with actual provider data. A manually declared spreadsheet that has not been verified for a long time is insufficient to prove that the managed scope is complete.

## 5. Threats and Security Objectives

Typical risk scenarios:

- **Administrative identity takeover:** an attacker uses a compromised session or key to alter permissions, create resources, read data, or disable controls.
- **Privilege escalation:** a role grants permissions beyond actual need, or allows granting additional privileges to oneself.
- **Overly broad cross-account trust:** a development workload can impersonate or use a role in production.
- **Uninventoried (shadow) accounts:** an account opened independently by a team without receiving the baseline or SOC monitoring.
- **Loss of investigative capability:** logs are not enabled, fail to export required event types, are disconnected, or are deleted along with a compromised account.
- **Misconfiguration due to change:** guardrails, owner tags, access permissions, or security services are modified without detection.
- **Failure to terminate lifecycle:** an old account still retains data, roles, or running resources even though the project has closed.

Corresponding assurance objectives can be stated as follows:

1. **Governance:** every account in assessment scope has a clear owner and lifecycle status.
2. **Identity protection:** special privileges are granted with control, authentication matches risk level, and revocation is possible.
3. **Isolation:** sensitive environments and data remain within approved boundaries; cross-boundary trust relationships are restricted.
4. **Observability:** logs and detection signals are sufficient to reconstruct critical events.
5. **Evidence integrity:** workload operators cannot easily modify or destroy trails needed for auditing unilaterally.
6. **Continuity:** deviations are detected, prioritized for remediation, retested, and tracked over time.

## 6. Security Baseline for Cloud Accounts

A **baseline** is an approved minimum set of requirements that each account must meet prior to and during operation. Below is an example account-level control set; specific conditions must be tailored to the platform, service types, risks, and internal policies.

| ID | Control | Desired pass condition | Evidence and verification |
|---|---|---|---|
| CA-01 | Inventory and ownership | Account has valid ID, environment, owner, data classification, and status | Reconcile inventory with account list from organization API, verify mandatory fields |
| CA-02 | Organization structure | Account belongs to the right organization/tenant, OU/management group/folder, and receives proper guardrails | Export hierarchy tree, attached policies, and evaluate effective scope |
| CA-03 | Administrative identities | Admin permissions use centralized identities where appropriate, MFA on privileged login paths, emergency access procedure exists | IdP configs, role assignments, authentication methods, emergency access test records |
| CA-04 | Least privilege | Human/workload roles have defined purpose, limited scope, periodic reviews; avoid long-lived keys when alternatives exist | IAM/RBAC policies, trust roles, approval records, permission usage history |
| CA-05 | Logging | Management events and required data events are collected per defined scope and sent to protected storage | Log collection status, source and destination configs, sample events received |
| CA-06 | Log protection | Log delete/modify permissions separated from normal ops; retention policy and change alerts enforced | Log store ACL/policy, retention settings, access-denied tests, alerts |
| CA-07 | Monitoring and drift | Changes to permissions, guardrails, logging, or risky configs are detected and have a handling owner | Detection rules, test events, tickets, and response timestamps |
| CA-08 | Keys and secrets | Key/secret usage permissions restricted; long-lived keys controlled and revoked when unneeded | Key policies, secret access permissions, rotation/revocation procedures, audit history |
| CA-09 | Regions and resources | Deployment regions, service types, or public resource exposure restricted per organizational requirements | Restriction policies, resource inventory, configuration scan results |
| CA-10 | Lifecycle termination | Decommissioned accounts have data handled, permissions/keys/connections revoked; evidence retained per policy | Account closure checklist, approvals, retention confirmation, final reconciliation |

### 6.1. Preventive Guardrails and Detective Controls

A single policy type should not be used to prove all security objectives.

- **Preventive:** restricts disallowed actions, such as organizational constraints limiting deployment regions or blocking the disabling of logging, where supported by the platform.
- **Detective:** identifies deviations from baseline, anomalous behavior, and accounts missing logs.
- **Corrective:** requires owners to remediate, automatically fixes configurations within a safe scope, or isolates permissions per incident procedures.
- **Compensating:** alternative measures evaluated and approved for a limited time when standard controls cannot yet be applied.

For example, an **AWS SCP sets maximum permission boundaries** for affected principals in member accounts; an SCP itself does not grant permissions and does not replace IAM policies. **Azure Policy** focuses on resource governance and compliance evaluation, not replacing all of Azure RBAC. **Google Cloud Organization Policy** sets supported constraints and must be reviewed alongside IAM. Therefore, seeing a policy attached is insufficient to conclude that final permissions or configurations are correct.

### 6.2. Privileged Accounts and Emergency Access

Privileged permissions can reside at multiple layers: root accounts, tenant-level identities, subscription admin roles, organization admins, IAM admins, or control over centralized authentication systems.

An appropriate process typically includes:

1. Using federated login with corporate identities and strong authentication for daily work.
2. Separating organization administration from application operations; using time-bound or on-demand approved permissions where possible.
3. Protecting root/super-admin credentials and emergency access paths; when a root account has separate credentials, tightly control them, enable MFA as supported, and avoid creating long-lived access keys.
4. Controlling who can assume roles, create keys, modify trust policies, or grant permissions to themselves.
5. Periodically checking unused accounts, long-lived credentials, and privileges no longer tied to duties.

For **break-glass (emergency) access**, you must both ensure usability when the IdP fails and limit abuse potential: store separately, restrict the number of custodians, log usage, alert, and review after every activation. Do not mark as passed simply because a procedure document exists; perform controlled tests for both accessibility and event logging.

## 7. Assurance Assessment: Requirement → Control → Evidence → Conclusion

A plausible-looking configuration is not evidence that a control is operating. An assurance assessment must answer **what object is being assessed, at what time, by what test, and against what pass criteria**.

Reference workflow:

~~~mermaid
flowchart LR
    R["Risks and objectives"] --> Q["Control requirements"]
    Q --> I["Control implementation"]
    I --> E["Evidence collection"]
    E --> T["Testing and reconciliation"]
    T --> F{"Meets criteria?"}
    F -- "Yes" --> P["Record result and continuous monitoring"]
    F -- "No" --> N["Finding, owner, remediation deadline"]
    N --> X["Remediation and retesting"]
    X --> E
~~~

### 7.1. Attributes of Good Evidence

**Trustworthy evidence** must satisfy the following attributes:

- **Clear provenance:** APIs, cloud inventory, system logs, identity management platforms, or approval records with a traceable source.
- **Complete scope:** account IDs, regions, event types, policies, and timestamps specified; checking one account does not prove compliance for the entire organization.
- **Timely:** includes collection timestamp and assessment period; evidence taken before a major change may no longer be valid.
- **Reconcilable:** links control ID, account ID, technical trace, and test outcome.
- **Tamper-resistant:** access controls on the evidence repository, access tracking, integrity verification, and appropriate retention.
- **Data-safe:** removes tokens, secret keys, and unnecessary sensitive data; restricts viewers by role.

**UI screenshots** can assist descriptions but often lack scope, timestamps, and repeatability. For critical controls, prioritize API data, logs, and test results stored in an access-controlled assessment pipeline.

### 7.2. Sampling Methods and Coverage

Not every organization can manually test every account to the same depth. You can combine:

- **Full automated checks:** API-measurable conditions such as registered accounts, baseline attachment, log configuration, and policy state.
- **Risk-based checks:** prioritizing production, sensitive data, organization-level administrative permissions, and accounts with prior findings.
- **Reasoned sampling:** used for approval workflows, owner reviews, or break-glass tests; document selection criteria and limits on generalization.
- **Post-change checks:** re-running affected controls when creating accounts, changing organization structure, or adjusting IAM/logging.

You must clearly distinguish between **"no defects found in the sample"** and **"the entire scope meets requirements."** These two conclusions carry different levels of assurance.

## 8. Technical Example: Inspecting an AWS Account

Suppose an organization manages multiple AWS accounts via AWS Organizations. The assurance team wants to verify that a new production account is inventoried and has management activity logging enabled.

The following commands **only illustrate a read-only data collection workflow**; profiles must be pre-configured and granted corresponding permissions. The account ID and trail name used in the example are hypothetical.

### Step 1 — Verify Which Identity You Are Using for the Check

~~~bash
aws sts get-caller-identity --profile audit
~~~

The output identifies the current principal and the AWS account used to call the API. If you inspect the wrong account or wrong role, all subsequent conclusions may have the wrong scope.

### Step 2 — Reconcile the Account List in the Organization

~~~bash
aws organizations list-accounts --profile org-audit --output json
~~~

This command usually needs to run from a context with appropriate organization permissions. Reconcile the returned list with the managed inventory: are any accounts missing an owner, placed in the wrong environment, or omitted from monitoring processes? Merely seeing an account in Organizations **does not prove** the account has received the full baseline.

### Step 3 — Check CloudTrail Sources and Logging Status

~~~bash
aws cloudtrail describe-trails \
  --include-shadow-trails \
  --region ap-southeast-1 \
  --profile audit

aws cloudtrail get-trail-status \
  --name arn:aws:cloudtrail:ap-southeast-1:111122223333:trail/org-trail \
  --region ap-southeast-1 \
  --profile audit
~~~

You must assess whether the trail actually applies to the target account, required regions, and required event types; whether events are delivered to the central destination; and whether that destination is protected. The status of a single trail is **insufficient** to verify organization-wide coverage, all regions, or all data events. CloudTrail has different log types and configuration options; recording only management events does not mean all data-read activities are tracked.

### Step 4 — Correlate Multiple Evidence Sources

For example, if CA-05 requires every production account to forward management logs to a central repository, the verification package needs to link:

1. The list of production accounts in the inventory and organization data at the time of inspection.
2. Effective logging configurations on each in-scope account/region.
3. Permissions of the log-receiving system and retention policies.
4. Valid test events confirmed to have arrived at the destination within the expected time window.
5. Logging configuration change history and alerts when logging is disabled.

Similarly in Azure, you can correlate subscriptions, Azure RBAC permissions, Azure Policy, Azure Activity Log, and log export destinations. In Google Cloud, you can correlate projects/folders, IAM, Organization Policy, Cloud Audit Logs, and log sink configurations. For each provider, read the exact documentation on event types and exclusions for the service in use.

## 9. Example Evidence Package

An assurance report should store enough metadata for someone else to retest. The following file illustrates a **reference data structure**, not a mandatory provider format:

~~~yaml
assessment_id: "CA-2026-11-028"
control_id: "CA-05"
control_name: "Management activity logging"
provider: "aws"
target:
  account_id: "111122223333"
  environment: "production"
  regions_assessed:
    - "ap-southeast-1"
assessed_at: "2026-11-28T08:00:00Z"
baseline_version: "cloud-account-baseline-v3"
required_condition: >
  In-scope management events are collected,
  sent to the central log repository, and protected per policy.
evidence:
  - type: "api-export"
    reference: "evidence/CA-05/organizations-accounts.json"
  - type: "configuration-export"
    reference: "evidence/CA-05/trail-config.json"
  - type: "delivery-check"
    reference: "evidence/CA-05/delivery-check.json"
result: "PASS_WITH_SCOPE"
limitations:
  - "Evaluated only declared region and event groups"
assessor: "cloud-assurance-team"
~~~

The value **PASS_WITH_SCOPE** is a convention in the example, reminding the reader that the conclusion is valid only within the described scope. A real system may use PASS, FAIL, NOT_APPLICABLE, or INCONCLUSIVE; consistent statuses must be defined before aggregating KPIs.

When defects exist, the record must also include **finding ID, impact, evidence, justified severity, responsible owner, remediation deadline, remediation measure, and retest evidence**. Do not mark a finding as resolved simply because a ticket transitioned to "Done."

## 10. Practical Scenario: Production Account Missing Partial Logs

A company has 18 AWS accounts, 6 of which are production. Operations just created account **payments-prod-02**, placed it in the production OU, and granted deployment permissions via a role. The configuration dashboard shows CloudTrail enabled; the assurance team begins checking CA-05.

**Finding:** API data shows an active trail focusing on certain management events; object data-access events required by internal policy for transaction-processing buckets have not been configured. The central log repository has not received corresponding test events.

This means:

- There is insufficient basis to conclude CA-05 **passes** for the transaction data scope.
- One should not infer that "all of CloudTrail is turned off"; management event types may still be logged normally.
- You must identify which buckets are in required scope, what data event types need enabling, logging costs, and how to protect data within logs.

**Verifiable remediation actions:**

1. Log a finding with exact scope, owner, impact level, and deadline.
2. Update data-event collection settings for approved in-scope resources; update provisioning baselines so new accounts do not repeat the mistake.
3. Generate an authorized test event and verify it arrives at the central log store with matching account, resource, and timestamp fields.
4. Re-evaluate access policies, retention, and change alerts for the log store.
5. Attach retest results, close the finding once criteria are met, and continue monitoring for drift.

The lesson is that **assurance must verify control effectiveness on risky activities**, rather than stopping at an "enabled" status displayed on a configuration page.

## 11. Continuous Monitoring, Exceptions, and Metrics

Passing a single assessment does not guarantee an account will always remain compliant. Permission changes, organizational restructuring, new services, or an uninventoried account can all create deviations. Therefore, baseline checks should be integrated into account creation workflows and re-run periodically or upon change events.

Useful metrics:

| Metric | Calculation or observation | Interpretation notes |
|---|---|---|
| Inventory coverage | Discovered accounts with valid owner records / total discovered accounts in scope | Needs a way to detect accounts outside the organization; an incomplete denominator makes rates look good but wrong |
| Logging coverage | Accounts meeting **all defined logging criteria** / total accounts requiring logging | Do not just count "service enabled"; consider event types, regions, destinations, and continuity |
| Privileged access review coverage | Validly reviewed privileged principals / in-scope privileged principals | Must include federated roles and technical accounts |
| Open baseline deviations | Open findings, by severity and age | Fewer findings does not mean reduced risk if scan scope was narrowed |
| Time to remediate | Time from detection to verified remediation | Separate fix implementation time from verification time |
| Overdue exceptions | Expired exceptions where the control is still failing or unrenewed | Every exception needs an owner, rationale, compensating controls, and expiration date |

For example, a report stating "100% of accounts have logging enabled" is unreliable if the inventory only contains 15 accounts while the organization actually has 3 unmanaged accounts. Denominator quality is just as important as check quality.

### 11.1. Exception Management

Some workloads cannot yet meet the baseline due to technical constraints or transition phases. A controlled exception must specify: the deviated control, affected account/resource, risk, root cause, compensating controls, approver, expiration date, and plan to return to compliance. Exceptions must never become permanent exemptions simply because a configuration is hard to fix.

### 11.2. Improvement Cycle

An assessment cycle can operate as follows:

1. **At account creation:** automatically verify inventory, owner, segmentation, identities, and logs before handoff.
2. **On configuration change:** re-verify policies, permissions, connectivity, and logging via event triggers.
3. **Daily or risk-based:** detect drift, unmanaged accounts, and anomalous signals.
4. **Per audit cycle:** sample-verify approvals, privilege usage, emergency access, and finding closures.
5. **After incidents or major changes:** update threat models, baseline criteria, evidence sources, and detection methods.

Specific frequencies must be based on risk level and operational capacity rather than imposing a single number on every organization.

## 12. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| "Having a separate account means production is isolated." | Must check cross-account roles, networking, CI/CD, organization policies, and data flows. |
| "Attaching a guardrail blocks all dangerous operations." | Must verify which policies actually take effect, for which principals and actions, along with platform exceptions. |
| "Enabling CloudTrail/Activity Log/Audit Logs is enough." | Must verify event-type scope, resources, regions, delivery pipelines, retention, and log protection permissions. |
| "No IAM users/roles means no access permissions remain." | Must check federated identities, service principals, workload identities, keys, trust policies, and higher-level permissions. |
| "A green dashboard screenshot proves the control passes." | Screenshots can lack scope and timestamps; reconcile APIs, logs, tests, or approval records. |
| "A closed account has no remaining obligations." | Log retention, data handling, audit records, and related cost/permission confirmations may still apply. |

## 13. Self-Check Questions

**Question 1.** An employee uses Microsoft Entra ID to administer three Azure subscriptions. Do the three subscriptions correspond to three independent login identities?

**Suggested answer:** Not necessarily. The identity may be managed at the tenant level and granted permissions across multiple subscriptions. When auditing, both the tenant/identity layer and effective permissions on each subscription must be examined.

**Question 2.** An AWS account has CloudTrail recording management events. Can we conclude that all object-read operations in buckets are logged?

**Suggested answer:** No. You must inspect the event-type and target-resource configurations, and verify delivery to the log destination. Management events and data events have different scopes.

**Question 3.** Why does an inventory system need to reconcile against provider APIs?

**Suggested answer:** Because manual records can miss new accounts, unowned accounts, or accounts outside the standard governance structure. An incomplete denominator distorts KPIs and assurance conclusions.

**Question 4.** Operations fixed a policy according to a ticket. When can the finding be closed?

**Suggested answer:** When retest evidence shows the control condition is met within the affected scope, assessment data is updated, and the responsible reviewer confirms per procedure.

## Conclusion

The cloud account is the anchor for **identity governance, environment isolation, policy enforcement, activity tracking, and accountability** on cloud platforms. In a security assurance program, account management must translate into measurable criteria: **which accounts are in scope, which requirements apply, which controls are operating, where evidence is collected, and how deviations are remediated and retested**. Only when this chain is complete does an organization have a reliable basis for concluding on the security assurance posture of its cloud infrastructure.
