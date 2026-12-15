# Shared Responsibility in Cloud Assurance

When moving a system to the cloud, an organization does not transfer all security responsibility to the provider. The Cloud Service Provider (*CSP*) protects the components and operations within the scope they control; the customer remains responsible for how the service is used, data, identities, configurations, and the software they deploy. **Shared responsibility** is the model that defines those obligations, including the overlapping areas that require coordination between both parties.

In **security assurance**, knowing "who is responsible" is only the first step. The organization must prove with appropriate evidence that each *security control* has been implemented, operates effectively, and has an owner to handle deviations when detected. A CSP certification does not replace inspecting the customer's cloud account configuration; conversely, scanning customer-side configuration cannot verify all controls inside the CSP's datacenters.

After this lesson, learners can identify responsibility boundaries across IaaS, PaaS, and SaaS; build a responsibility matrix down to the control level; collect evidence from both sides; and operate an assessment, monitoring, and remediation process throughout the service lifecycle.

## 1. Understanding Responsibility Boundaries Correctly

A commonly used phrasing is:

- **Security *of* the cloud**: the CSP protects the infrastructure, platform, and components they operate within the committed service scope.
- **Security *in* the cloud**: the customer protects applications, data, identities, configurations, and the resources they have the authority to manage.

This is a guiding rule, not a legal or technical boundary that applies identically to every product. For example, the CSP may operate an encryption key management service, yet the customer must still manage key usage policies, administrative permissions, and key lifecycle according to the chosen service option. A single control mechanism may have **multiple tasks performed by different parties**.

Four concepts must be distinguished:

| Concept | Question to answer | Example |
|---|---|---|
| **Responsibility** | Which party must perform or provide what? | The CSP maintains physical servers; the customer configures access permissions to the data store. |
| **Accountability** | Who must ensure the final outcome is controlled and accept the risk? | The organization's system owner is accountable to governance for using the cloud securely. |
| **Control / authority** | Which party actually has the capability to change configurations or operate the component? | The customer can edit IAM policies, but cannot patch the OS of the CSP's physical host. |
| **Assurance evidence** | Based on what can obligations be assessed as met? | CSP audit reports within the relevant scope, IAM configurations exported via API, access test results. |

A requirement can be a coordinated responsibility while still needing to be **broken down into smaller obligations with clear owners**. For example, the requirement "only authorized persons may access data" includes protecting the CSP's infrastructure, enforcing the service's access policy, and managing user authorization on the customer side. Simply writing "both parties are jointly responsible" makes the control difficult to enforce and verify.

### What Does Responsibility Depend On?

Before assigning responsibilities, you must identify the **specific service**, deployment model, enabled/disabled features, data storage regions, contracts/SLAs, managed options, encryption methods, and involved third parties. Both may be called a "cloud database," yet OS patching responsibility for a self-managed VM differs from platform patching responsibility for a managed database service.

A provider may use subcontractors (*subservice organizations*); a cloud-consuming organization may also hire a *managed service provider* (MSP). Outsourcing operations does not automatically remove the organization's accountability. Obligations must be clearly documented in contracts and verified with evidence from the relevant supply chain.

## 2. Typical Division Across IaaS, PaaS, and SaaS

| Layer or activity | IaaS: virtual machines, virtual networks, disks | PaaS: managed runtime / database | SaaS: complete application |
|---|---|---|---|
| Datacenters, physical equipment, virtualization platform | CSP operates and protects | CSP operates and protects | CSP operates and protects |
| Operating system and system software | Customer administers and patches the VM OS; CSP protects the host | CSP typically manages the OS/runtime included in the service; customer manages configurable components | CSP manages the infrastructure and SaaS application |
| Application source code and libraries | Customer | Customer for self-deployed applications; CSP for platform components | CSP for the SaaS product; customer for self-managed integration code, scripts, and add-ons |
| Network configuration and access points | Customer configures security groups, network routes, virtual firewalls; CSP protects the underlying network | CSP protects the underlying network; customer sets up public/private endpoints, ACLs, and provided connectivity | CSP protects the application network; customer configures access, device, and integration options where supported by the service |
| Accounts, identities, and permissions | CSP protects the IAM service; customer assigns permissions, MFA, and account lifecycle | Similar; plus application identities and service access permissions | CSP enforces the product's login/authorization mechanisms; customer manages users, groups, SSO/MFA, and permissions within the tenant |
| Data, classification, sharing, retention | Customer decides policies and protection configurations | Customer decides policies and service options; CSP operates the managed data component | Customer remains responsible for data policies, sharing, and retention periods within feature/contract limits |
| Logging, backup, and recovery | CSP provides capabilities per service; customer enables, configures, monitors, and tests recovery for what they manage | Responsibility split by service, support tier, and selected retention policy | Depends on features, contract, and data export scope; customer must still define requirements and verify capability to meet them |

**Note:** This table illustrates typical trends, not a commitment by any specific CSP. For example, a "managed database" may have its engine patched by the CSP within a defined scope, yet the customer must still configure access, security parameters, allowed version levels, maintenance windows, and test application impact. Final decisions must be based on the responsibility documentation **of the exact service** and the terms in effect.

The practical rule is: **the higher the level of service abstraction, the more technical layers the CSP typically operates**, yet the customer's obligations for data governance, user authorization, risk assessment, and compliance still remain.

## 3. Turning the Responsibility Model into Verifiable Controls

An IaaS/PaaS/SaaS diagram is not enough to evaluate assurance. You must go from **security objective → in-scope components → each party's obligations → evidence → test → conclusion**.

Suppose an enterprise operates an order-processing application consisting of:

- An API running on an IaaS virtual machine.
- A transactional database as a managed database.
- An object storage repository storing invoices and customer documents.
- An IAM system used to grant permissions to administrators, applications, and employees.

Illustrative control matrix:

| Control objective | CSP obligations to clarify | Customer obligations | Customer-side evidence / verification |
|---|---|---|---|
| Restrict privileged access | Protect and operate the IAM service and provided authentication mechanisms | Enable MFA, enforce least privilege, remove unused accounts, conduct periodic reviews | List of principals/roles, MFA configurations, access review results, queries detecting overly broad permissions |
| Protect the API operating system | Protect the IaaS host and virtualization platform | Patch the VM OS, configure hardening, EDR, and login permissions | Patch reports, configuration baselines, VM vulnerability scan results |
| Protect the managed database | Operate, patch, and protect CSP-managed layers per service scope | Restrict connectivity, assign DB permissions, configure TLS, backups, and security parameters | Configuration snapshots, list of DB users, unauthorized connection tests, restore drills |
| Prevent public exposure of documents | Protect infrastructure and enforce object storage policy mechanisms | Block public access, set up policies/ACLs, classify data, control sharing | Policy-as-code, configuration snapshots, authorized anonymous access tests |
| Protect keys and encrypted data | Operate encryption and key management functions per the chosen option | Choose encryption mode, assign key usage permissions, define key rotation/disabling rules | Encryption configurations, key policies, change history, and access tests |
| Incident detection and response | Record and notify CSP-scope incidents per service/contract terms | Enable audit logs, forward logs, detect anomalous behavior, respond within the tenant | Log configurations, test events, SIEM alerts, drill records |
| Service recovery | Provide per-service redundancy/backup capabilities as committed | Set RPO/RTO, configure and verify backups, perform application recovery drills | Backup history, restore reports, data reconciliation results, and recovery time |

In the table, "CSP obligations to clarify" indicates where you must **cross-check service documentation/contracts**, rather than treating it as a default guarantee. If the CSP is responsible for implementing a measure, the customer may not be able to inspect CSP servers directly; in that case, appropriate independent evidence and residual risk must be defined.

### Do Not Use "Shared" in Place of Specific Assignment

For example, the objective "encrypt data at rest" typically needs to be split into:

1. **CSP:** provides and operates the service's encryption mechanism, and protects infrastructure components and keys within CSP-managed scope.
2. **Customer:** selects the appropriate encryption option, configures key usage permissions, and governs customer-controlled keys if choosing a customer-managed key.
3. **Assurance team:** inspects evidence of CSP platform protection, encryption status on each resource, key usage permissions, and exceptions.

If customer-managed keys are used, losing the key or mistakenly revoking permissions can render data unreadable even while the cloud service remains operational. Encryption responsibility must cover both **confidentiality and recoverability**.

## 4. Two Sources of Evidence: From the CSP and From the Tenant Itself

### 4.1. Evidence Provided by the CSP

Depending on risk level, regulations, and service terms, an organization may use:

- **Shared responsibility** documentation and the service's specific operating scope, along with change history.
- Independent assessment reports such as **SOC 2 Type II**, **ISO/IEC 27001** certificates, audit reports, or control attestations made accessible by the CSP.
- Descriptions of **system scope**, geographic regions, subservice organizations, audit exceptions/opinions, the audited period, and controls customers are required to implement themselves (*Complementary User Entity Controls* – CUECs, if stated in the report).
- Contractual commitments regarding data protection, incident notification, availability, security, investigation support, data processing locations, and evidence access rights.
- Architecture documentation and security features that can be verified against the actual service in use.

You cannot conclude "the application is compliant" solely because the CSP holds certifications. You must read the **scope**, **validity period**, **exclusions**, **exceptions**, and **customer obligations**. An organization-level certification of the CSP also does not automatically prove that a specific feature or tenant configuration has been properly enabled.

CSP evidence can often only be shared under confidentiality terms. The assurance repository must enforce access control, record provenance, and never upload confidential reports to public repositories.

### 4.2. Evidence the Customer Must Generate

Cloud/platform teams, development teams, and security teams should produce verifiable evidence:

| Evidence category | Data to retain | Common mistakes |
|---|---|---|
| Resource configuration | Snapshots from cloud APIs, IaC, policies, and collection timestamps | Taking only a one-time screenshot without tracing the resource/version |
| Identity controls | Roles, policies, MFA, account lifecycle, grant/revoke logs | Listing only users while omitting service accounts and cross-account permissions |
| Technical testing | Configuration check results, vulnerability scans, access tests, restore tests | Having a "PASS" result without criteria, inputs, or test scope |
| Control operation | Audit logs, alerts, incident tickets, handling results, change approvals | Proving a tool is enabled without proving it is monitored/acted upon |
| Governance and risk | Control owner, risk assessments, time-bound exceptions, risk acceptance decisions | Leaving exceptions indefinite or without an assigned owner |

Each piece of evidence should include at least **control ID, asset/service ID, environment, responsible owner, timestamp, scope, collection method, result, and secure storage location**. For continuous controls, a maximum evidence age must be defined. Information containing secrets, tokens, personal data, or sensitive details must be redacted/filtered and access-controlled before storage.

## 5. Cloud Assurance Process Based on Shared Responsibility

The following process can be implemented as a continuous loop in development and operations:

1. **Scoping:** inventory accounts/subscriptions/projects, regions, services, resources, data flows, data classification levels, connections to external systems, and subservice providers. Pinpoint where CSP control ends and where customer control begins.
2. **Defining objectives and controls:** derive from security, legal, contractual, and risk assessment requirements. You may reference NIST CSF, NIST SP 800-53, or CSA Cloud Controls Matrix; do not substitute "framework mapping" for actual verification.
3. **Assigning work:** create a matrix per control/resource; clearly identify the executor, internal accountable owner, consulted parties, handoff mechanisms, and CUEC obligations if applicable.
4. **Defining pass criteria:** write verifiable criteria, such as "all interactive admin accounts use MFA," "no bucket containing sensitive data allows public access," "DB recovery meets approved RTO/RPO." Set thresholds based on organizational policy; do not treat examples as mandatory standards for every environment.
5. **Collecting and verifying evidence:** review CSP reports within the exact scope, inspect tenant configurations via API/IaC, run authorized tests, and reconcile observed data against criteria.
6. **Recording conclusions and handling findings:** classify as pass/fail/insufficient evidence/not applicable; assign owner, priority, remediation deadline, and retest evidence. Assess residual risk and approve exceptions through an authorized party.
7. **Monitoring on change:** verify in pull requests and deployment pipelines, periodically review permissions and CSP reports, alert on *configuration drift*, and reassess when regions, services, contracts, or providers change.

A control with **insufficient evidence** must not be marked "PASS." Missing evidence must be surfaced as a separate status requiring action, especially at release gates with assurance requirements.

### Customer-Side RACI

For each control, identify who is **Responsible** (executes), **Accountable** (answers for the outcome), **Consulted**, and **Informed**. Typically, there should be only one accountable owner within the organization for a specific decision, even if multiple people execute tasks. Internal RACI does not replace the CSP's contractual obligations.

For example, with object storage configuration: the platform team writes default policies, the product team classifies data and approves sharing needs, the security team performs independent verification, and the service owner is accountable for accepting risk on their resources. If unauthorized public access is detected, the ticket must have an owner and closure evidence.

## 6. Example Assurance Record for a Control

A small record can be attached in a control register or GRC system, helping avoid generic assessments based solely on product names:

~~~yaml
control_id: CLOUD-DATA-ACCESS-01
asset_id: order-invoices
environment: production
service_model: object-storage
objective: "Only authorized identities may read invoices"

provider:
  obligation: "Operate storage mechanism and enforce access policies"
  evidence_required: "Service documentation and in-scope assurance evidence"

customer:
  accountable: "Order Service Owner"
  responsible: "Cloud Platform Team"
  obligations:
    - "Block public access"
    - "Apply least privilege for applications and operators"
    - "Log access according to policy"

verification:
  criteria:
    - "No policy-violating public configuration"
    - "No read access outside approved principals"
    - "Audit logs enabled and forwarded to designated storage"
  method: "IaC scan, cloud API check, and controlled access test"
  frequency: "Every deployment and on review schedule"
  evidence_location: "Access-controlled internal evidence repository"
  result: "PENDING"

remediation:
  owner: "Cloud Platform Team"
  tracking_ticket: null
~~~

This is an **example data structure**, not a configuration for direct deployment. Placeholder strings for team names, resource names, controls, and frequencies must be replaced with real values. The initial state is PENDING; it transitions to PASS only when evidence satisfies all criteria.

Suppose the pipeline detects that the invoices bucket is configured as public. The CSP may still be protecting the storage servers, core network, and policy engine as committed. However, **the customer violated their permission-configuration obligation**, so the assurance conclusion for the access control is FAIL. Remediation includes blocking public access, inspecting logs to assess potential data exposure, handling as an incident if needed, fixing IaC/baseline, and re-running verification. Finding closure evidence must demonstrate both the new configuration and retest results.

## 7. Overlapping Areas Frequently Overlooked

### Identity and Access

CSPs typically provide IAM, token services, or SSO features. Customers must protect root/admin accounts, choose authentication policies, and control service principals, workload identities, cross-account permissions, and API keys. If using a third-party identity service, also verify group sync paths, permission revocation, and incident handling. The fact that a CSP supports MFA **does not mean** MFA is enabled for every subject requiring protection.

### Encryption and Key Management

You must clearly define encryption in transit, encryption at rest, CSP-managed versus customer-managed keys, key usage permissions, rotation, logging, and recovery procedures. Default encryption settings are insufficient to conclude data protection if accounts have overly broad access or backups do not share the same protection level. Having "encryption" must not be treated as automatic proof of end-to-end confidentiality.

### Logging, Monitoring, and Investigation

CSPs usually own internal platform logs; customers see the telemetry set provided by the service. The organization must decide which log types to enable, retention periods, synchronization targets, alerts, responders, and forensic requirements. When an incident occurs, a coordination procedure is needed to obtain information from the CSP, preserve tenant-side evidence, and assign response steps.

### Backup, Recovery, and Availability

Service *durability* or an uptime SLA does not equate to the ability to recover the entire application after misconfiguration, accidental deletion, or ransomware. You must distinguish CSP-provided capabilities from customer backup policies, independent copies if needed, retention, restore testing, and DR plans. Verify via actual RPO/RTO testing against approved targets.

### Personal Data Protection and Compliance

CSPs may offer data processing agreements, region selection features, and subprocessor information. The organization must still determine processing purposes, data classification, applicable compliance bases, access rights, retention durations, deletion procedures, and how to handle data subject requests. Compliance scope depends on laws, party roles, and specific contracts; **CSP certification does not automatically transfer into compliance certification for the customer**.

### Multi-Cloud, Hybrid, and Third-Party Services

For systems connecting multiple CSPs, on-premises networks, CDNs, SIEMs, CI/CD tools, or MSPs, each **responsibility handoff interface** must be documented: who manages connection certificates, who monitors data-flow logs, who revokes keys during an incident, and who is responsible for backups once data leaves the origin system. Gaps often appear right where both sides assume the other will handle it.

## 8. Common Misconceptions and Their Impact on Assurance

| Misconception | Why it is wrong | Proper verification |
|---|---|---|
| "Using the cloud means the CSP handles all security." | Customers still manage many configurations, accounts, data, and workloads. | Read boundaries per service and build a control-level matrix. |
| "The CSP has SOC 2/ISO 27001, so the system is secure." | Reports have their own scope/audit periods and do not verify tenant configurations. | Review scope, exceptions, CUECs; collect additional tenant evidence. |
| "Managed service means no configuration or updates needed." | Customers often retain authority over policies, versions, endpoints, access, and compatibility changes. | Check the "customer responsibilities" section of the exact service and chosen options. |
| "Enabling logs means monitoring is in place." | Logs may lack sources, lack retention, lack alerts, or go unactioned. | Send test events, trace to alerts/tickets, and evaluate the response process. |
| "Having backups means recovery is possible." | Backups may be corrupted, too old, or fail to restore all application dependencies. | Conduct restore drills and measure RPO/RTO. |
| "Checking once at go-live is enough." | Permissions, configurations, versions, and service scopes change continuously. | Integrate checks into CI/CD and schedule reassessments upon change. |

## 9. Review Questions Before Concluding

Use these questions during design reviews, cloud onboarding, internal audits, or pre-release checks:

- **Scope:** Are all relevant services/regions/accounts and data flows identified? Are there subservice providers or external integrations?
- **Responsibility:** Does every obligation have an executor and an internal owner? Have "shared" items been split into verifiable tasks?
- **CSP evidence:** Do documents/reports cover the exact service, period, and scope in use? Are there unaddressed exceptions or unmet CUECs?
- **Customer evidence:** Do configurations, permissions, logs, test results, and restores prove the objective? Is evidence sufficiently fresh and traceable?
- **Findings:** Do FAIL, insufficient-evidence, and exception cases have owners, deadlines, risk levels, and retest plans?
- **Continuity:** Is there a mechanism to detect drift and reassess when services, contracts, regions, permissions, or architectures change?

**Assessment completion criterion:** Every control in scope has an evidence-based conclusion, explicitly stating responsibilities, evidence limitations, and risk handling status. Unverified items must remain tracked and never implicitly treated as passed.

## 10. Scenario Exercise

A development team migrates an HR application from self-managed servers to SaaS. The provider states it has data encryption, security certifications, and periodic backups. During testing, the team discovers that users can share employee records outside the organization via public links.

**Question:** Given the provider's stated security controls, who is responsible for the improper sharing? What evidence is needed to conclude and remediate?

**Suggested answer:**

1. Identify the SaaS product's sharing features and effective permission policies; check documentation/contract to see what mechanism the CSP operates and what the customer has authority to configure.
2. If the customer manages sharing policies, tenant administrators must block unauthorized sharing, restrict permissions, review already created links, and determine the scope of potentially exposed data. The CSP is responsible for operating the enforcement mechanism as committed; if there are signs that mechanism malfunctioned, open an investigation request with the CSP.
3. Collect before/after sharing configurations, lists of links and permissions, available access/export logs, impact triage records, remediation tickets, and retest results. Protect personal data during evidence collection.
4. Add default policies, sharing approval workflows, alerts, and periodic checks. Do not use CSP certifications as a reason to ignore tenant-level findings.

This exercise illustrates the core principle of **Cloud Assurance**: responsibility must always be tied to a specific component and action; assurance can only be concluded from evidence covering both what the CSP executes and the obligations the cloud-consuming organization must fulfill.
