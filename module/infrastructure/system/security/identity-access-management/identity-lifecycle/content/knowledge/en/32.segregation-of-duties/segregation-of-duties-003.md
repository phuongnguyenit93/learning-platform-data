# Toxic Combinations: Conflicting Permission Sets in Segregation of Duties (SoD)

> **Chapter: Segregation of duties.** A **toxic combination** is a combination of permissions, roles, capabilities, or duties that, when simultaneously held or executed by one principal within a **relevant scope and context**, creates unacceptable risk such as self-approval, fraud, unchecked data modification, or bypassing safeguards. This is the core problem of **Segregation of Duties (SoD)**: separating conflicting duties so no single individual or uncontrolled privilege chain can initiate, approve, complete, and conceal a sensitive transaction. Within the **IAM Identity Lifecycle**, toxic combinations can emerge when a Joiner receives the wrong permission group, a Mover accumulates old and new access, or after a Leaver old access lingers in the IdP, SSO, SCIM, applications, PAM, and service accounts.

## Learning Objectives

After this lesson, you will be able to:

1. Explain **toxic combinations** and distinguish them from a single sensitive permission, role overlap, and an **SoD violation** that occurred on a specific transaction.
2. Differentiate **Static SoD (SSoD)**, **Dynamic SoD (DSoD)**, session/transaction-level rules, and combinations of two or more capabilities.
3. Identify toxic combinations by **subject, action, resource, tenant, amount, timing, business relationships, and inheritance paths**.
4. Design an **SoD conflict matrix/rule catalog** and an **effective-permissions** detection model rather than relying solely on role names.
5. Apply **preventive, detective, corrective, and compensating** controls, exception workflows, independent approvals, JIT/PAM, and audits.
6. Connect SoD to **Joiner–Mover–Leaver, HR/IGA, IdP/SSO, SCIM, RBAC/ABAC/PBAC**, service identities, and privileged accounts.
7. Design positive/negative tests, cross-application conflict testing, handling of stale caches/late events, and effective-access reconciliation.

## 1. Introductory Scenario: One Person Both Creating and Disbursing Funds

An enterprise splits its payment process into three duties:

- **VendorMasterEditor**: create and modify vendor information, including receiving bank accounts.
- **InvoiceApprover**: approve invoices and confirm payment obligations.
- **PaymentReleaser**: release payment orders once control conditions are satisfied.

If Minh holds all three permissions and can exercise them within the **same legal entity/payment scope**, Minh could create a nonexistent vendor, approve an invoice, and transfer funds without independent oversight.

| Principal | Effective Permissions | Scope | Initial Assessment |
| --- | --- | --- | --- |
| Lan | Create payment requests, cannot approve/transfer | Tenant B | No defined conflicting combination. |
| Minh | Edit vendor bank account + release payment | Tenant B | **Potential toxic combination** if independent gates are missing. |
| Chi | Approve invoices tenant A + release payments tenant B | Two unrelated tenants | **Do not conclude from role names alone**; check whether cross-tenant bypass is possible. |
| Hung | Create and approve, but system forbids self-approving own invoices | Same tenant, transaction DSoD | Role overlap exists; risk reduced by runtime checks if enforced properly. |
| service-payments | Read approved payments list and submit payout orders | Scoped only to items with valid signatures/approvals | Risk depends on trust, override rights, and ability to forge approvals. |

**Note:** "Toxic" is an **organization-defined risk label**; there is no universal toxic role-pair table for every system. Conclusions must account for **actual capability to act, resource scope, transaction relationships, transaction value, and active controls**.

## 2. Terms to Distinguish

| Term | Meaning | Example |
| --- | --- | --- |
| **Segregation of Duties (SoD)** | Principle of separating conflicting responsibilities. | A payment creator does not self-approve that payment. |
| **Toxic combination** | Combination of capabilities that can lead to unacceptable risk. | Changing payee bank account + releasing payment. |
| **Conflicting entitlement** | Two or more entitlements creating a conflict zone per policy. | vendor.bankAccount.write + payment.release. |
| **Static SoD (SSoD)** | Prevents one principal from being assigned conflicting roles/permissions **simultaneously** within policy scope. | No one may hold PaymentCreator and PaymentApprover together if policy forbids. |
| **Dynamic SoD (DSoD)** | May hold the roles but **must not combine their use** in a prohibited session/transaction/context. | Invoice creator must not approve that same invoice. |
| **SoD rule/constraint** | Policy specifying permission set, scope, conditions, and violation handling. | DENY invoice.approve if createdBy = subject. |
| **SoD conflict** | An access request or held access matching conflict conditions. | New request forms a prohibited permission pair. |
| **SoD violation** | Actual state or behavior violating an SoD constraint. | User self-approves an invoice despite prohibition. |
| **Mitigating/compensating control** | Alternate control reducing risk when full duty separation is infeasible. | Independent post-review, amount caps, dual authorization. |
| **Residual access** | Access remaining effective past the time it should have been revoked. | Old role after Mover persisting in a SaaS local account. |

A **GlobalAdmin** role can be dangerous even before pairing with anything else. That is **excessive privilege** or overly broad privilege; when GlobalAdmin can self-grant one side of a conflict pair, **indirect privilege escalation paths** must also be assessed.

### Toxic Combinations Are Not Necessarily Pairs

A rule may require **three capabilities present together**:

~~~text
Toxic set T1:
    { vendor.create, invoice.approve, payment.release }

Toxic set T2:
    { iam.grantRole, iam.approveRoleRequest }

Toxic set T3:
    { production.deploy, audit.disable, audit.logDelete }
~~~

Sometimes two permissions suffice to create risk; other times **all three** are required to complete the fraud chain. Do not force every rule into pairs if doing so causes **false positives** or misses multi-step combinations.

## 3. Business Processes and Trust Boundaries

SoD originates from **process risk**, not merely application role naming. Before writing rules, model which duties a single principal **must not independently control end to end**.

### Procure-to-Pay Example

~~~mermaid
flowchart LR
    V["Create/edit Vendor"] --> I["Create Invoice"]
    I --> A["Approve Invoice"]
    A --> P["Release Payment"]
    P --> B["Reconcile bank statement"]
    G["SoD policy & independent checks"] -.-> V
    G -.-> A
    G -.-> P
    G -.-> B
~~~

Control points may include:

1. Whoever creates/edits a payee must not self-release payouts to that payee.
2. Whoever creates an invoice must not self-approve that invoice.
3. Whoever releases payments must not delete/alter reconciliation and audit evidence.
4. Approvers must hold authority matching tenant, cost center, and amount limit.
5. Vendor bank changes may require independent verification before the first payout is sent.

### Other Business Domains

| Domain | Capability A | Capability B or C | Risk |
| --- | --- | --- | --- |
| **Finance** | Create/edit vendor | Release payment | Payout to wrong/fictitious account. |
| **Payroll** | Edit payroll sheet or salary bank account | Approve/run payroll | Self-adjust compensation. |
| **IAM/IGA** | Request GlobalAdmin grant | Self-approve and provision grant | Non-independent privilege escalation. |
| **HR/IAM** | Edit HR status or manager | Self-approve access driven by that data | Fabricate basis for access. |
| **Cloud/Security** | Modify firewall/production policy | Disable/delete audit | Conceal risky changes. |
| **CI/CD** | Edit app code | Self-approve merge and deploy production | Push unreviewed changes to production. |
| **Data governance** | Grant data export rights | Self-execute export or delete audit | Increases unauthorized exfiltration risk. |
| **Database** | Modify transaction data | Delete logs or self-confirm reconciliation | Hide invalid edits. |
| **Secrets** | Rotate/create privileged credential | Modify policy permitting its use | Open uncontrolled access paths. |

**Combinations matter only when they govern overlapping processes/resources.** A tenant A invoice creator and tenant B approver may not conflict if tenant isolation is strictly enforced; yet a cloud role able to assume into both tenants renders paper boundaries ineffective.

## 4. Static SoD: Prohibiting Concurrent Assignment of Conflicting Access

**Static SoD (SSoD)** places a constraint at **grant time or held-access state**, such as prohibiting one person from being assigned both VendorBankAccountEditor and PaymentReleaser within one legal entity.

### Rule Example

~~~text
RULE SSoD-FIN-01
scope:
    legalEntity = LE-B
forbiddenCombination:
    { vendor.bankAccount.write, payment.release }
effect:
    BLOCK_NEW_GRANT
resolution:
    revoke conflicting old grant OR reject requested grant
~~~

Before assigning a new role, IAM/IGA computes **current effective entitlements** and tests whether adding the role creates a conflicting set:

~~~text
current = { vendor.bankAccount.write, report.read }
requested = { payment.release }

after = current UNION requested

if forbiddenCombination subsetOf after
   and resourceScopeOverlaps:
    DENY_OR_REQUIRE_CONTROLLED_EXCEPTION
~~~

**SSoD alone does not stop out-of-band actions** if an application retains direct roles, local admins, or stale sessions/tokens. Reconcile **observed/effective access** at target systems.

### When Is SSoD Appropriate?

- Two duties should never be held concurrently by the same person in the same unit.
- The action is too risky to rely solely on runtime conditions.
- Operational data lacks fidelity for per-transaction checks.
- Numerous APIs/paths are hard to instrument; blocking grants early is the first line of defense.

**Limitation:** Overly rigid SSoD can block legitimate work across **distinct tenants, projects, or legal entities** despite zero permission overlap. Rules should therefore carry explicit scopes rather than matching two role names regardless of resource.

## 5. Dynamic SoD: Holding Roles Without Self-Completing a Transaction

**Dynamic SoD (DSoD)** typically evaluates **who performed prior steps on the same transaction object**, which roles are active in a session, and contextual conditions.

### Invoice Example

~~~text
PERMIT invoice.approve WHEN
    subject.hasPermission("invoice.approve")
    AND subject.lifecycleStatus == ACTIVE
    AND invoice.tenantId in subject.approvedTenants
    AND invoice.status == PENDING_APPROVAL
    AND invoice.createdByIdentityId != subject.identityId
    AND invoice.amount <= subject.approvalLimit

ELSE:
    DO_NOT_PERFORM_APPROVAL
~~~

Lan may create invoice A and approve invoice B created by someone else if business policy permits, yet must not approve **invoice A itself**. This is transaction-level DSoD, not a blanket ban on Lan holding both roles.

### Session-Level DSoD

Some systems allow a user to be eligible for multiple roles while **activating only one role within a given administrative session**, or require context switching and independent approval before performing the next step. This must be enforced at the **PEP/PDP and target session**, not merely by disabling a UI button.

### Check Identity, Not Only Username

~~~text
createdBy:
    SaaS user = finance-user-88
    IAM identity = IAM:ID-LAN-2041

approver:
    privileged SaaS user = admin-lan
    IAM identity = IAM:ID-LAN-2041

Conclusion: same person.
~~~

SoD must compare **trusted identity correlation**. Comparing only local usernames or emails lets a user approve via a second account and bypass DSoD.

## 6. Toxic Combinations by Pair, Group, and Permission Graph

### Simple Conflict Matrix

| Permission A | Permission B | Constraint | Rationale |
| --- | --- | --- | --- |
| VendorBankEditor | PaymentReleaser | Same legal entity and ability to act on the same vendor. | Prevent changing payee details and releasing funds. |
| InvoiceCreator | InvoiceApprover | Same invoice, createdBy=approver. | Prevent self-approving transactions. |
| UserRoleRequester | UserRoleApprover | Same request and beneficiary. | Prevent self-approving access. |
| PayrollEditor | PayrollRunner | Same payroll cycle/company. | Prevent self-modifying and disbursing payroll. |
| ProductionDeployer | AuditDisable | Same production environment. | Prevent altering prod and hiding evidence. |
| AccessPolicyEditor | AccessPolicyApprover | Same policy change. | Prevent self-approving broad access policies. |

This is an **illustrative matrix** for instruction, not a turnkey standard. Organizations must define risk tiers, control models, and exceptions tailored to their processes.

### Hyperedge: Three Capabilities Forming a Conflict

If a transaction is unsafe only when one person holds **all of A, B, and C**, a pair-based model can over-alert:

~~~text
Toxic set:
    { vendor.create, invoice.approve, payment.release }

User X holds vendor.create + invoice.approve:
    does not necessarily violate this three-capability toxic set.

User X holds all three in the same legalEntity:
    creates a conflict per policy.
~~~

This can be modeled as a **hypergraph**: each node is a capability and a hyperedge is the conflicting capability set. **Predicates over scope, time, and transaction relations** are also needed; a graph cannot replace business-condition checks.

### Access-Path Graphs Find Indirect Permissions

~~~mermaid
flowchart TD
    H["Human IAM identity"] --> G1["FinanceOperations Group"]
    H --> G2["ProductionSupport Group"]
    G1 --> R1["VendorBankEditor role"]
    G2 --> R2["PaymentReleaser role"]
    R1 --> V["vendor.bankAccount.write"]
    R2 --> P["payment.release"]
    H --> I["Cloud role: iam.policy.write"]
    I --> E["Can self-grant other roles"]
    V --> C["Scope-aware SoD evaluation"]
    P --> C
    E --> C
~~~

A user need not be assigned two roles directly; a permission can come via **nested Groups**, inherited roles, delegated roles, or the ability to self-assign roles. SoD checks must evaluate **effective capabilities within policy scope**, not merely role names shown on a User screen.

## 7. Distinguishing Direct Grants, Effective Roles, and Executed Actions

| Data Layer | Question | Limitation |
| --- | --- | --- |
| **Requested access** | What new access is the user asking for? | Not guaranteed to be approved. |
| **Approved access** | Which permissions were approved for the right scope/time? | Not guaranteed to be provisioned. |
| **Provisioned/observed grant** | Which account/role/Group does the target report? | May miss local ACLs/tokens or dynamic policy access. |
| **Effective access** | Which actions does the application/resource actually allow? | Depends on context, tenant, policy, session, and freshness. |
| **Executed action** | Which transaction steps has the principal performed? | Requires accurate audit/transaction history for DSoD. |

For example, Minh no longer holds the PaymentReleasers Group in the IdP after a Mover, yet an **app-local role** still grants payment.release. IdP-only SoD checks report no conflict while effective permissions remain toxic.

**A single role may contain multiple toxic capabilities.** If FinanceSuperUser includes vendor.bankAccount.write and payment.release, checking "does the user hold two roles?" misses **intra-role** conflicts. Roles must be decomposed into effective actions/permissions.

### Conclusion Levels

- **Potential conflict:** conflicting combination assigned and appears to overlap per policy.
- **Confirmed access conflict:** trusted data proves the principal can exercise conflicting capabilities within relevant scope.
- **Runtime SoD violation:** a prohibited action was actually executed on a transaction or resource.
- **Unknown/incomplete:** cannot prove absence of conflict due to missing Group, role, identity mapping, or application permission data.

Distinguishing these levels prevents both **false positives** and **false assurance**.

## 8. Designing a Rule Catalog for Toxic Combinations

Rules should be documented as artifacts with an owner, risk description, scope, and enforcement logic.

| Field | Purpose |
| --- | --- |
| ruleId, version, owner | Identification and change management. |
| businessProcess | Procure-to-pay, payroll, IAM, CI/CD… |
| severity/riskTier | Prioritize remediation by impact and likelihood. |
| conflictMode | STATIC, DYNAMIC, SESSION, TRANSACTION, or combined. |
| forbiddenCapabilities | Set of actions/permissions forming the conflict. |
| resource/tenant/legalEntity scope | Defines intersection conditions. |
| relationPredicate | E.g., invoice.createdBy = subject.identityId. |
| applicability/effectiveAt | Conditions and effective window of the rule. |
| enforcement | Block grant, block action, require independent approver… |
| compensatingControl | Conditional risk-mitigation measures. |
| exceptionPolicy | Who may approve, scope, endAt, evidence. |
| evidenceRequired | Required data and tests to conclude. |

### Illustrative SSoD Rule YAML

**Lesson-defined format**, not a standard SoD, SCIM, XACML, or Cedar schema:

~~~yaml
ruleId: SOD-PAY-001
version: 4
owner: FinanceControl
mode: STATIC
riskTier: HIGH
businessProcess: procure-to-pay
forbiddenCapabilities:
  - vendor.bankAccount.write
  - payment.release
scope:
  sameLegalEntity: true
  overlappingResourceRights: true
effect: BLOCK_NEW_GRANT
exception:
  allowed: true
  requiresIndependentSecurityAndFinanceApproval: true
  maxDurationHours: 8
  requiresCompensatingControls: true
evidence:
  - trustedIdentityMapping
  - effectiveGrants
  - resourceScope
  - approvalAndException
~~~

### Transaction-Level DSoD Rule

~~~yaml
ruleId: SOD-INVOICE-002
version: 3
owner: AccountsPayable
mode: DYNAMIC
action: invoice.approve
resourceType: INVOICE
denyWhen:
  - approverIdentityIdEqualsCreatedByIdentityId
  - approvalAmountExceedsApproverLimit
require:
  - currentIdentityIsActive
  - authorityCoversInvoiceTenant
  - invoiceIsPendingApproval
  - trustedTransactionHistory
~~~

**Note:** This DSoD example includes business authorization conditions; an actual policy engine must define **boolean semantics**, missing-data handling, and ensure PIP errors never turn into Permits.

## 9. Detecting Toxic Combinations Across Multiple Data Sources

An SoD analyzer typically correlates data from multiple sources:

| Source | Attributes Provided | Risk if Omitted |
| --- | --- | --- |
| **HR/contract** | identity, department, manager, JML state, endAt. | Using old job access or terminated accounts. |
| **IAM/IGA** | Desired entitlements, approvals, role catalog, exceptions. | Sees only intended access, missing target reality. |
| **IdP/directory** | Groups, app assignments, sign-in state. | Stale tokens/cookies, local roles outside IdP. |
| **SCIM** | User/Group provisioning, local IDs and memberships if supported. | Misses all ACLs/roles or app sessions/tokens. |
| **Application API** | Direct grants, resource roles, transaction creators/approvers. | Directory-only role analysis may be wrong. |
| **Cloud IAM/PAM** | Trust, role assumption, privileged eligibility/sessions. | Self-escalation and JIT paths missed. |
| **Audit/transaction store** | Who created/approved/executed each transaction. | Cannot enforce Dynamic SoD. |
| **Service registry** | Owner, workload identity, environment, scope. | Ownerless bots may combine sensitive permissions. |

### Principal Resolution

~~~text
HR person      = HRIS:EMP-2041
IAM identity   = IAM:ID-2041
IdP account    = issuer-a / sub-88
Finance user   = tenant-b / scim-user-901
Admin account  = cloud-b / admin-2041
~~~

Do not merge solely by email or displayName. SoD must resolve **accounts linked to the same person** within the right namespace/tenant; for workloads, identify the machine principal, owner, and service permissions separately rather than equating a bot owner with every bot action.

### Read Full Groups/ACLs and Inherited Paths

APIs may paginate, nest Groups, or inherit roles. If only the first page is read, or a connector lacks permission to read admin grants, a "no conflict" result is **untrustworthy**. Record **snapshot completeness, sourceVersion, observedAt, policyVersion**, and unverified sources.

## 10. Scope and Context Reduce False Positives

Toxic combinations cannot be judged accurately by two role names alone.

### By Tenant and Legal Entity

~~~text
User X:
    VendorEditor tenant-A
    PaymentReleaser tenant-B

If policy forbids the combination in the same tenant/legal entity:
    do not conclude toxic if rights do not intersect.

Yet if User X has cross-tenant admin or assume-role rights:
    check effective tenant scope; it may still be toxic.
~~~

### By Amount and Level of Authority

An employee may be allowed to prepare and approve small-value transactions while barred from self-approving above a threshold. Amount limits are an **ABAC condition**, not proof that low-value combinations are always safe.

### By Transaction Object Itself

- Creating invoice A and approving invoice B does not necessarily violate DSoD.
- Creating invoice A and approving invoice A is typically a DSoD conflict when prohibited by policy.
- Changing vendor X's bank account and releasing payment to vendor Y may carry different risk than acting on vendor X.
- Reading a low-sensitivity repository differs from modifying production code and disabling logging.

### By Time

If a User holds Role A in November and Role B from December, there may be no **concurrent SSoD**, yet unrevoked sessions/tokens/grants from A maintain **effective overlap**. For long-running transactions, creator/approver history may require checking past role holders, not only current roles.

### Systems Must Explain Decisions

A useful alert for reviewers:

~~~text
Rule: SOD-PAY-001 v4
Subject: IAM:ID-MINH-88
Capability A: vendor.bankAccount.write
    via SaaS direct role VendorEditor / legalEntity LE-B
Capability B: payment.release
    via IdP Group PaymentOperators / legalEntity LE-B
Scope intersection: LE-B
Status: POTENTIAL/CONFIRMED based on verified access paths
Owner: FinanceControl
Next step: remove grant B or initiate controlled exception
~~~

An alert stating only "Toxic: TRUE" without rule, scope, access path, or source data leaves accountable owners unable to act reliably.

## 11. Preventive, Detective, Corrective, and Compensating Controls

| Category | Timing | Example | What Must Be Proven |
| --- | --- | --- | --- |
| **Preventive** | Before or at grant/use time. | IGA blocks grants creating SSoD; API blocks invoice self-approval. | Rules cover the right grant paths and PEPs. |
| **Detective** | Observing state or actions. | Scan conflicting roles, check creator==approver events. | Complete snapshots and accurate transaction matching. |
| **Corrective** | After detecting a violation. | Revoke entitlement, terminate session, fix role mapping. | Readback and verification of actual access removal. |
| **Compensating** | When full separation is infeasible. | Independent approval, enhanced monitoring, amount caps, post-review. | Controls are independent, operational, and approved. |

A **detective** control does not stop fraud that already occurred; an IGA **preventive** check does not block manually assigned app-local access. Combine layers according to risk.

### Practical Three Lines of Defense

- **Business process owners** define which duties create material fraud or error risk.
- **IAM/IGA and Security** formalize rules, permission sources, authority, approvals, and exception tracking.
- **Application/platform owners** enforce checks at APIs and actual resources.
- **Audit/compliance** evaluate independence, evidence, and control effectiveness.

Department names and structures vary across organizations; the essence is **never allowing one principal to set rules, waive rules, and self-certify compliance** without oversight.

## 12. Preventing Toxic Combinations at Grant and Approval Time

Access requests must be checked before provisioning jobs execute.

~~~mermaid
flowchart TD
    R["Access request / Joiner / Mover"] --> I["Resolve identity, scope,<br/>existing effective grants"]
    I --> C["Simulate after-grant capabilities"]
    C --> E{"Toxic combination<br/>in resource scope?"}
    E -->|No| A["Approve per policy<br/>and lifecycle"]
    E -->|Yes| D["BLOCK / REVIEW<br/>no auto-grant"]
    D --> M["Remove old rights, narrow scope,<br/>or approved exception"]
    M --> C
    A --> P["Provision via right connector"]
    P --> V["Readback + effective access check"]
    V --> O["Audit / Reconciliation"]
~~~

### Three Key Controls in Access Requests

1. **Simulation:** compute access state after adding the new entitlement; check existing roles and access paths, including indirect access.
2. **Approval authority:** if conflicted, the beneficiary must not self-approve exceptions; match by **IAM identity**, not username alone.
3. **Pre-provisioning revalidation:** if the user underwent Mover/Leaver or received other grants while waiting, re-evaluate toxic combinations against the **latest state**.

### Multi-Stage Approval Does Not Guarantee SoD If Approvers Overlap

~~~text
Required approvals:
    Manager AND FinanceControl

Resolved:
    managerAccount = lan@company
    financeAccount = admin-lan@company
Both map to IAM:ID-LAN-2041

If policy requires two independent individuals:
    quorum = 1 person, NOT 2 persons.
~~~

A **quorum** must count distinct independent persons/authorities per policy; two accounts clicking Approve does not create two independent controls.

## 13. SoD in Joiner: Blocking Toxic Grants From Day One

**Joiners** may have accounts pre-created before their start date, assigned birthright Groups, or granted role-based access. Risk begins when policies auto-assign a **composite role** bundling conflicting capabilities.

### Onboarding Controls

1. HR/contract sources provide authoritative **identity, job code, department, effectiveAt**.
2. IAM performs proofing/account correlation to avoid confusing newcomers with old accounts or recycled emails.
3. The role catalog maps job codes to **effective capabilities**, not merely displayed Group lists.
4. **Pre-grant SoD checks** compare existing and proposed access within the proper tenant/resource scope.
5. When conflicts arise, require owners to adjust duties, pick narrower roles, or deny grants; exceptions require a dedicated workflow.
6. **Pre-provisioning** must not unlock business permissions before the approved start date.
7. After provisioning, read back roles/Groups/ACLs at targets and verify actual access.

### Example: Composite Role With Hidden Capabilities

~~~text
JobCode = FINANCE_OPERATIONS
Birthright = FinanceOperationsRole

FinanceOperationsRole includes:
    invoice.create
    invoice.approve
    report.read

Rule DSoD:
    forbids invoice creator from self-approving same invoice

Outcome:
    Does not necessarily ban the whole role if runtime DSoD is trustworthy;
    yet the system must prove invoice-level PEP enforcement.
~~~

If the organization chooses SSoD barring holding both capabilities, the composite role must be **split or redefined** prior to granting. **Do not assume DSoD suffices** when the application cannot verify transaction creators.

### Canceled Joiner Events

If HR cancels onboarding, all pending provisioning tasks must be invalidated by version/effectiveAt; prevent previously approved jobs from **retrying and granting** toxic combinations to an invalid identity.

## 14. SoD in Mover: The Hazard of Accumulating Old and New Access

**Mover** transitions are a very common source of toxic combinations: an employee shifts roles and the system **adds new Groups without removing old entitlements**.

### Scenario

Lan worked as **VendorMasterEditor**, then transferred to the payouts team and is proposed for **PaymentReleaser**.

| Stage | Access in IAM | Access in Target App | SoD |
| --- | --- | --- | --- |
| Before Mover | VendorBankEditor | VendorBankEditor | No payment.release yet. |
| Mover starts | VendorBankEditor to revoke; PaymentReleaser needs approval. | VendorBankEditor persists due to SCIM timeout. | Potential conflict. |
| Grant runs before old revoke | PaymentReleaser granted. | Both VendorBankEditor and PaymentReleaser. | **Effective toxic combination** if scopes overlap. |
| After proper remediation | Only valid PaymentReleaser. | Old role removed, sessions/tokens checked. | No in-scope conflict remains. |

### Mover Sequencing

No single sequence fits every system, yet high-SoD transitions require considering:

- **Revoke-before-grant**: remove old rights, read back confirmation, then grant new rights; avoids toxic overlap windows, though it may cause brief work interruption.
- **Restricted transition**: temporarily block sensitive actions at the PEP or guard via MOVER_PENDING state until both sides converge.
- **Atomic transition** where supported: swap permission sets within a transaction or policy version.
- **Compensation**: if new grant succeeds while revoke fails, restrict sessions/lock actions and investigate; **do not mark Mover complete**.

**The primary hazard is effective overlap**, not merely whether an IAM dashboard shows two roles. Pre-Mover access tokens or app-local sessions can retain old capabilities after Group removal.

### Old Approvals Do Not Authorize New Duties

A prior VendorBankEditor approval cannot justify retaining access after a Mover if new duties do not need it. Workflows must evaluate **entitlement ownership** and valid duration, removing ungrounded access.

## 15. SoD in Leaver, Suspension, and Rehire

**Leaver** handling first requires **revoking all effective access paths**, not just resolving a conflict between two roles. Still, toxic combinations help prioritize the highest-risk paths.

### Paths to Check

- IdP accounts, Groups, and app assignments.
- SCIM Users/Groups, direct roles, and local admins.
- JIT/PAM eligibility and active privileged sessions.
- OAuth access tokens, refresh tokens, PATs/API keys, SSH keys, certificates.
- Resource ACLs, cloud trusts/delegations, service impersonation.
- Shared secrets known by the departing user, if still accepted.

Once a User is disabled in the IdP, an unexpired self-contained token may still be accepted offline by a Resource Server. **SCIM success or IdP disabled status does not mean capabilities of a toxic set are unusable**.

### Guarding Against Post-Leaver Retries

~~~text
v31: JOINER grants VendorBankEditor
v32: MOVER revokes VendorBankEditor, requests PaymentReleaser
v33: LEAVER revokes all employee grants

Delivery order:
    v33 completed
    v32 delayed grant tries to run

Required:
    no new PaymentReleaser grant after v33
    no restored VendorBankEditor from old v31 retry
~~~

Provisioning workers must **check current lifecycle state**, sourceVersion/effectiveAt, and active approval validity **immediately before acting at the target**, not only when receiving the event.

### Suspension

During temporary suspension, organizations may preserve account and audit records while blocking designated actions. SoD checkers must understand **usability state** rather than assuming directory-visible grants remain usable normally.

### Rehire

Rehired employees do not automatically regain all prior roles, exceptions, or approvals. If they previously held two conflicting roles before leaving, recompute from the new job rather than automatically unioning historical grants.

## 16. IdP/SSO, SCIM, and Authorization in SoD

SoD governs **permissions and actions**, while identity protocols serve distinct roles.

| Layer | Can Provide | Does Not Automatically Guarantee |
| --- | --- | --- |
| **HR/IGA** | JML, business roles, approvals, SoD rules, desired grants. | App-local roles and expired-access tokens/sessions. |
| **IdP/SSO** | Authentication, subject, Groups/claims, MFA context. | Application transactions obey DSoD. |
| **SCIM** | User/Group synchronization via connectors. | Immediate revocation of resource access and sessions/tokens. |
| **RBAC** | Functional roles and permissions. | Protection of per-invoice creator/approver relationships. |
| **ABAC/ReBAC** | Resource attributes, tenant, creator/owner relations. | Fresh attributes if PIP fails/caches are stale. |
| **PBAC/PDP** | Policy Permit/Deny evaluation and rule combining. | API enforcement of Deny without a PEP. |
| **PAM/PIM** | Expiry/JIT/eligible/admin sessions, credential controls. | Termination of all prior target sessions/certificates. |
| **Application/PEP** | Action blocking at transactions and resources. | Accurate decisions if lifecycle data is stale. |

### Why Group Claims in a JWT Are Not Enough

An IdP-signed JWT may contain an InvoiceApprover role issued prior to a Mover. The signature proves **claims at issuance time**, not that the role remains valid post-Mover. If a Resource Server trusts the JWT without proper guards/revocation, a policy-violating DSoD or SSoD step may succeed.

### Why SCIM Groups Are Not an SoD Engine

SCIM typically creates/updates Users and Groups. SCIM schemas do not define business risks between **vendor.bankAccount.write** and **payment.release**. IAM/IGA and applications require role-to-capability mappings, SoD rules, and runtime enforcement; targets may also hold **direct grants** outside Groups.

### Permit Decisions Depend on Multiple Layers

~~~text
Login succeeded at IdP
    does not imply
payment.release is allowed.

SCIM Group membership updated
    does not imply
every old token or direct permission is revoked.

IGA detected no toxic role pair
    does not imply
runtime transaction has no DSoD violation.
~~~

## 17. Toxic Combinations With Privileged Access and PAM

Privileged access creates **indirect paths** bypassing ordinary duty pairs.

### Example IAM Management Permission Conflict

~~~text
Capability A:
    accessRequest.create for GlobalAdmin

Capability B:
    accessRequest.approve for same beneficiary

Capability C:
    iam.role.assign for GlobalAdmin

If one person controls A, B, C:
    they can self-request, self-approve, and self-assign privileges.
~~~

Anyone able to **edit approver mappings** or **modify SoD policies** can also create bypasses even without holding Capability B directly. Toxic-set analysis must cover **policy administration, delegation, and trust**.

### CI/CD Example

A developer able to edit code and self-approve merges creates risk. If they can also **deploy to production** and **disable auditing**, concealing incidents becomes easier. This is not necessarily identical across every repository: inspect branch protections, review requirements, environment approvals, blast radius, and immutable logs.

### JIT/PAM Reduces Risk Without Erasing Conflict Nature

- **JIT** limits **how long** high privileges can be used.
- **JEA** restricts **actions** and resources within a session.
- **PAM** enforces brokering, approvals, and credential/session monitoring.
- **SoD rules** must still govern whether conflicting roles may be **eligible**, **activated**, or **used on the same transaction**.

Two roles may never be active concurrently yet still create risk if a person can **alternate activations** to complete a whole business chain lacking transaction-level checks. JIT/role activation restrictions therefore **do not replace all DSoD**.

### Persistent Sessions/Certificates

If a JIT grant expires while an issued SSH/RDP session or cloud token stays valid, a window to exercise old capabilities persists. When reviewing toxic combinations, evaluate **active credentials/sessions** beyond role assignments.

## 18. Non-Human Identities and Human–Machine Action Chains

An automation system may hold broad permissions without an HR manager. SoD in service-to-service environments must ask:

1. Which workload executes each action?
2. Who can **modify source code, configuration, pipelines, or policies** of the workload?
3. Can a service principal both create requests and call the approval API?
4. Are token issuers, audiences, environments, and resource scopes restricted?
5. Can anyone **impersonate the workload** or retrieve secrets to bypass human segregation?
6. Does the workload have active auditing and a valid technical owner?

### Example: Approval Service and Payment Executor

~~~text
payment-approval-service:
    allowed: approve payment after authorized human decision

payment-executor:
    allowed: release already-approved payments

Risk:
    one deployment credential can edit code for both services;
    or one principal can forge approvals and call payment.release.
~~~

**Do not assume every pair of bots with the same owner violates SoD.** Assess **actual control rights and trust boundaries**; a service owner may be accountable for operations without holding rights to alter approval history or production secrets.

### When a Service Owner Leaves (Leaver)

If an employee owning service-payment leaves, do not blindly delete a live transaction-processing bot. Instead:

- Transfer service ownership.
- Revoke personal human rights and credentials/secrets the departing user could know.
- Review service roles and trusts; narrow scope if warranted.
- Preserve or replace legitimate workloads under change control.
- Check SoD rules and effective access post-handover.

### Non-Human Identities Should Not Receive "Approve All" Authority

Automation may **verify conditions** and trigger workflows, yet must not act as an independent business approver when the organization requires an authorized human decision. Automated policy approvals may exist for low-risk cases, but must be **pre-designed and approved by the organization**, not used as a shortcut around human approvers.

## 19. Exceptions for Toxic Combinations: When Full Segregation Is Infeasible

A small company may lack staff for every step, or an emergency may require one employee to handle multiple roles. This **does not automatically make a toxic combination safe**; approved, bounded risk-mitigating controls are required.

### A Complete Exception

| Attribute | Example |
| --- | --- |
| exceptionId | EX-SOD-2026-044 |
| ruleId | SOD-PAY-001 v4 |
| subjectIdentityId | IAM:ID-2041 |
| capabilities | vendor.bankAccount.write + payment.release |
| resource scope | tenant-b / legalEntity LE-B / vendor V-99 |
| justification | Resolve stuck transaction within operating window |
| approver | Independent FinanceControl + Security |
| startAt/endAt | 09:00–10:00 with explicit timezone |
| compensating controls | Value cap, second confirmation, immutable audit |
| monitoring owner | FinanceControl |
| review/expiry | Auto-expire + next-day post-review |

### Handling Principles

1. **Exceptions must bind to specific rules and scopes**; never use an unbounded bypassSoD flag.
2. **No self-approval:** beneficiaries must not self-approve exceptions.
3. **Do not open an entire tenant** when only one object or transaction is needed.
4. **Prefer shorter durations** and session/credential controls.
5. **Compensating mechanisms must be genuinely independent**, with evidence and an accountable owner.
6. **Expiries must be enforced**, not merely text fields in a ticket.
7. Upon expiry, revoke grants/activations, check tokens/sessions, and close the review with evidence.

### Suitable vs. Unsuitable Compensating Controls

| Example | Assessment |
| --- | --- |
| An independent approver separately confirms the transaction before release. | Can reduce risk if the approver is truly independent and able to block. |
| Small transaction caps, limited transaction counts, and immutable audits. | Can limit blast radius; residual risk still needs evaluation. |
| Daily independent post-review with anomaly alerts. | Valuable for detection; does not stop damage already done. |
| The holder of toxic access reviews their own logs. | Lacks independence; weak compensating control. |
| Admin can delete logs and marks "monitored." | No assurance of evidence integrity. |
| Exceptions with no expiration date "to avoid re-requesting." | Prolongs standing toxic combinations, high risk. |

### Break-Glass

Break-glass is a special rescue process when normal systems are unavailable. Never write logic where **a PDP/PAM timeout Permits everything**. If an emergency workflow lets one person perform conflicting duties, stricter controls on identity, duration, scope, logging, alerting, and post-review are required.

## 20. Risks of False Positives, False Negatives, and Rule Quality

**False positive:** SoD checker flags toxic yet no usable permission path exists, e.g., Role A applies only to tenant A and Role B only to tenant B.

**False negative:** SoD checker reports clean because it reads only direct roles, missing local admin rights or nested Groups.

### Sources of Inaccuracy

| Cause | Error Type | Improvement |
| --- | --- | --- |
| Matching by role name without resolving actions. | False negative or false positive. | Versioned role-to-capability mappings. |
| Ignoring tenant/legalEntity. | False positive. | Intersect over trusted resource scopes. |
| Ignoring nested/inherited Groups. | False negative. | Effective membership and path graphs. |
| Identity mapping by email. | Both types; can revoke the wrong person. | Stable identity IDs and account correlation. |
| Stale tokens/Groups after Mover. | False negative when viewing only IAM desired. | Observed/effective access and freshness checks. |
| Ignoring transaction creator. | False negative DSoD. | Runtime checks by object ID and actor ID. |
| Overbroad rule across all employees. | False positive, workflows stall. | Scope by action, tenant, risk, and time. |
| Unreachable resource metadata. | Unknown mistaken for clean. | Classify Indeterminate/Incomplete, withhold new grants. |
| Rights to edit policies/assume roles. | False negative privilege escalation. | Evaluate indirect permissions and trust relationships. |
| Ignoring expired exceptions. | False negative. | TTL/expiry enforcement and policy revalidation. |

**A "0 conflicts" result does not prove system safety** if coverage is low. Reports must document rule versions, data sources, counts of scanned principals/resources, missing data, and unverified paths.

## 21. SoD Conflict Evaluation Workflow From Request to Remediation

~~~mermaid
flowchart TD
    A["Role request / JML event / review campaign"] --> B["Resolve identity + account links<br/>and lifecycle state"]
    B --> C["Collect direct + inherited + dynamic access"]
    C --> D{"Data complete, fresh,<br/>and scoped?"}
    D -->|No| X["INDETERMINATE/REVIEW<br/>do not auto-grant"]
    D -->|Yes| E["Simulate capabilities after change"]
    E --> F["Match toxic sets + scope + relations"]
    F --> G{"SoD conflict?"}
    G -->|No| H["Apply approvals + policy guards"]
    G -->|Yes| I["BLOCK or controlled exception"]
    I --> J["Independent review / scope reduction"]
    J --> E
    H --> K["Provision / enforce at application"]
    K --> L["Readback + test effective rights"]
    L --> M{"Matches desired & SoD?"}
    M -->|Yes| N["VERIFIED + audit"]
    M -->|No| O["PARTIAL_FAILURE + containment"]
~~~

### Seven Implementation Steps

1. **Identify duties to segregate:** Finance, HR, Security, and Platform owners identify fraud risks and control duties.
2. **Build rule catalog:** define toxic sets, scopes, SSoD/DSoD types, owners, risk tiers, and exceptions.
3. **Collect comprehensive access data:** IAM desired, IdP/SCIM/app observed, roles, nested Groups, trusts, PAM, transaction history.
4. **SoD evaluation:** resolve capabilities, intersect scopes, evaluate transaction conditions, and inspect effective permissions.
5. **Decide:** deny new grant, revoke old, narrow scope, or route exception to independent approvers.
6. **Enforce and verify:** block at PEPs or update target entitlements; read back state and test effective access.
7. **Audit and observe:** log rule/version, identity, resource, outcome, errors, residual risk, tracking until verified.

### Never Use an Approval Step to Paper Over Missing Data

If a PIP cannot read an access source or User mapping is ambiguous, an approver cannot meaningfully sign off "not toxic." Run **risk-based investigation or containment**, never defaulting to "Approved because data unavailable."

## 22. Pseudocode for Toxic Combination Checks

The pseudocode below expresses a conceptual algorithm. Do not use directly as a production implementation, since systems differ in semantics for policies, indirect rights, timing, and transactions.

### SoD Check at Grant Request Time

~~~text
checkGrantForToxicCombination(subjectRef, requestedGrant):
    subject = resolveTrustedIdentity(subjectRef)
    if subject is unresolved:
        return BLOCK_MAPPING_CONFLICT

    lifecycle = loadAuthoritativeLifecycle(subject)
    if lifecycle is unavailable or lifecycle.disallowsGrant:
        return BLOCK_NO_PERMISSION_TO_GRANT

    current = collectEffectiveCapabilities(
        subject = subject,
        sources = requiredIdPAndAppAndPamSources,
        includeDirect = true,
        includeInherited = true,
        includeDelegated = true
    )
    if current.isIncomplete or current.isStaleBeyondPolicy:
        return BLOCK_INDETERMINATE_WITH_REVIEW

    simulated = simulateAfterGrant(
        currentCapabilities = current,
        requestedGrant = requestedGrant,
        roleToActionMapping = currentApprovedCatalog
    )

    findings = []
    for sodRule in approvedSoDRules:
        relevant = sodRule.appliesTo(subject, requestedGrant.context)
        if not relevant:
            continue

        if simulated.containsAll(sodRule.forbiddenCapabilities)
           and scopesOverlap(simulated, sodRule.scope)
           and sodRule.additionalConditionsHold(simulated):
            findings.add(explainConflict(sodRule, simulated))

    if findings not empty:
        audit(findings, sourceVersions, policyVersion)
        return BLOCK_OR_ROUTE_TO_CONTROLLED_EXCEPTION

    return CONTINUE_TO_NORMAL_APPROVAL
~~~

### DSoD Check at Invoice Approval Time

~~~text
approveInvoice(actorAuthn, invoiceId):
    actor = validateAuthnAndResolveIdentity(actorAuthn)
    invoice = loadTrustedInvoiceWithVersion(invoiceId)
    if actor unresolved or invoice unresolved:
        return NO_APPROVAL

    subject = loadCurrentLifecycleAndRoles(actor)
    if subject.lifecycleStatus != ACTIVE:
        return DENY
    if not policyAllows(actor, "invoice.approve", invoice):
        return DENY

    createdBy = resolveTrustedCreatorIdentity(invoice)
    if createdBy cannot be verified:
        return BLOCK_INDETERMINATE
    if createdBy == actor.identityId:
        audit("SOD_SELF_APPROVAL_DENY", invoiceId)
        return DENY

    return approveWithinTransactionIfUnchanged(
        invoiceId = invoiceId,
        expectedVersion = invoice.version,
        approverIdentityId = actor.identityId
    )
~~~

Between check and commit, the invoice can change (**TOCTOU**). Transactions or conditional updates are needed to ensure creator, status, amount, and scope still hold upon execution.

### Guarding Against Late JML Events

~~~text
applyPrivilegeGrant(task):
    state = readCurrentLifecycleAndApprovedScope(task.identityId)
    if task.sourceVersion is superseded by state:
        return SUPERSEDED_NO_GRANT
    if state.lifecycleStatus != ACTIVE:
        return BLOCK
    if not approvalValidForCurrentRoleAndResource(task):
        return BLOCK
    if newGrantCreatesToxicCombination(task):
        return BLOCK
    return provisionIdempotentlyAndReadBack(task)
~~~

**Never assume every source shares one global monotonic counter.** SourceVersion/effectiveAt must carry per-source/per-identity semantics, and incomparable events must be handled safely.

## 23. Testing Toxic Combinations and SoD

Testing must cover **allowed cases, conflicts, missing data, lifecycle changes, and actual target permissions**, spanning both provisioning requests **and** runtime actions.

### Test Matrix

| ID | Scenario | Expectation |
| --- | --- | --- |
| SOD-T01 | User holds only VendorEditor within proper scope. | No toxic-set finding requiring PaymentReleaser. |
| SOD-T02 | Add PaymentReleaser in the same legalEntity. | Block grant or handle exception per policy. |
| SOD-T03 | Two roles in strictly isolated tenants with no cross-tenant path. | No false positive if rule requires same tenant. |
| SOD-T04 | Cross-tenant assume-role trust exists even though roles are in different tenants. | Detect overlapping effective scope. |
| SOD-T05 | User holds a composite role containing both capability A and B. | Detect conflict despite a single role name. |
| SOD-T06 | Conflicting pair formed via nested Group. | Detect inherited entitlement. |
| SOD-T07 | Application holds a direct grant outside IdP Groups. | Detect at app; do not certify clean from IdP alone. |
| SOD-T08 | Toxic rule requires three capabilities; User holds only two. | Do not report violation of three-capability rule prematurely. |
| SOD-T09 | User holds all three capabilities in the same scope. | Conflict per rule; do not miss hyperedges. |
| SOD-T10 | Creator self-approves own invoice. | DSoD Deny; invoice state unchanged. |
| SOD-T11 | Creator approves another user's invoice if policy permits. | Do not over-block merely because both roles exist. |
| SOD-T12 | Approver uses another admin account sharing the same IAM identity. | DSoD still blocks self-approval. |
| SOD-T13 | User holds InvoiceApprover role yet different tenant. | Deny via tenant/authority guard. |
| SOD-T14 | Transaction creator cannot be verified. | Do not Permit automatically; record Indeterminate. |
| SOD-T15 | New policy updates role-to-action mapping. | Re-evaluate toxic sets and run regression. |
| SOD-T16 | Joiner has role provisioned before startAt. | Do not unlock business access early. |
| SOD-T17 | Mover revokes old grant and provisions new grant in proper order. | No effective toxic overlap outside boundaries. |
| SOD-T18 | Mover fails old-role revoke while new role is granted. | Detect, block/contain, PARTIAL_FAILURE. |
| SOD-T19 | Leaver has app session/JWT with old role. | Block actions per revocation policy; measure residual paths. |
| SOD-T20 | Old Joiner job retries after Leaver. | Do not re-grant permissions. |
| SOD-T21 | Rehire returns in a different role. | Do not auto-restore historical exceptions/grants. |
| SOD-T22 | User has right to edit IAM policy to self-grant roles. | Detect privilege escalation path. |
| SOD-T23 | Employee has JIT eligibility for both roles. | Assess alternating activations and transaction DSoD. |
| SOD-T24 | PAM revokes grant yet admin session retains access. | Do not report verified while action remains executable. |
| SOD-T25 | Workload can forge approvals and release payments. | Detect machine toxic capability/trust. |
| SOD-T26 | Service owner leaves (Leaver). | Hand over owner, rotate secrets as appropriate, avoid blindly deleting valid service. |
| SOD-T27 | Exception has owner/scope/endAt and independent approver. | Enforce strictly within approved bounds. |
| SOD-T28 | Exception expired yet old token retains access. | Block/revoke within required bounds, do not auto-extend. |
| SOD-T29 | One person casts two votes via two accounts. | Does not satisfy independent quorum if policy requires two individuals. |
| SOD-T30 | PIP fails to read last page of Group API. | INCOMPLETE; never report No Conflict. |
| SOD-T31 | PDP errors during privileged action request. | Do not auto Permit/Approve All. |
| SOD-T32 | API returns 403 yet DB committed invoice APPROVED. | Test FAILS; unauthorized side effect occurred. |

### Illustrative Gherkin

~~~gherkin
Feature: SoD toxic combinations remain blocked across lifecycle

  Scenario: A mover cannot hold toxic finance permissions
    Given Minh has vendor bank-account edit access in legal entity B
    And a Mover event requests payment release access in entity B
    When IAM evaluates the proposed grant
    Then the toxic combination rule is triggered
    And conflicting access is revoked before incompatible access is usable
    And target effective permissions are verified

  Scenario: The creator cannot approve the same invoice
    Given Lan created invoice INV-91
    And Lan has a technically valid InvoiceApprover role
    When Lan attempts to approve INV-91
    Then the action is denied by dynamic SoD
    And the invoice remains unapproved

  Scenario: A second account does not bypass independent approval
    Given a privileged request benefits identity IAM-ID-2041
    And the user signs in with another account linked to that identity
    When the user attempts to approve their own request
    Then the approval is rejected
    And no valid independent approval is recorded

  Scenario: An incomplete role snapshot never certifies no conflicts
    Given an app role endpoint omits inherited permissions
    When the SoD scanner builds a conflict assessment
    Then it marks evidence coverage incomplete
    And it does not certify a clean result
~~~

### Positive and Negative Assertions

- **Positive:** legitimate, non-conflicting users in the right tenant/resource can still work; avoid hurting availability through overbroad rules.
- **Negative:** toxic scenarios are blocked **before side effects occur**, including via direct APIs, batch jobs, and old sessions.
- **Idempotency:** retried requests do not duplicate grants or bypass pre-grant SoD.
- **Race:** concurrent grants of two different roles cannot both succeed if the combined state violates SSoD.
- **Readback:** revokes complete and effective access is verified, rather than trusting API success responses alone.

## 24. Race Conditions and SoD Consistency

A common bug occurs when two separate workflows grant access concurrently:

~~~text
Time T0:
    User holds neither A nor B.

Worker W1:
    check User has no B -> PASS
    prepare grant A

Worker W2:
    check User has no A -> PASS
    prepare grant B

Time T1:
    both grants succeed
    final User has A + B -> TOXIC
~~~

This is **write skew/race** where each worker checks individually without protecting the combined state. Options include:

1. **Serialize** entitlement mutations per identity/resource conflict domain.
2. **Optimistic concurrency** via version/ETag and retries with re-evaluation.
3. **Atomic constraints** in the grant store if checks share the transaction.
4. **Guards at the Resource Server** blocking conflicting actions even before provisioning converges.
5. **Continuous detection/containment** to catch lingering distributed conflicts rapidly.

### Policy Version Mismatch

If PDP A runs SoD rule v4 while app B runs v3, decisions may diverge. Manage **rule versions, rollout strategy, compatibility, invalidation, and audits**. Never let an older policy version override hard guards already enforced by an authoritative source.

### Missing PIP and Fail-Closed

When invoice creatorIdentityId cannot be read, the API cannot confirm the actor **differs from the creator**. For actions with mandatory DSoD, never assume they differ in order to Permit. Return 403 or a system error per contract, **without performing the approval**, and log the source failure.

## 25. SoD Reviews, Audits, and Metrics

An SoD system needs evidence of **rules, data, decisions, and enforcement**:

| Audit Field | Purpose |
| --- | --- |
| ruleId/version, severity | Explains the conflict policy. |
| identityId, accountRefs, principalType | Identifies exact person/workload and linked accounts. |
| capabilities and access paths | Proves where each permission originated. |
| resourceRef, tenant, legalEntity | Identifies overlapping scopes. |
| transactionId/creator/approver | Proves transaction-level DSoD. |
| lifecycle status/effectiveAt/sourceVersion | Proves JML transitions. |
| grant source, observedAt, data completeness | Evaluates data freshness and trustworthiness. |
| requestedGrant/approver/approvalVersion | Shows how new access was requested or approved. |
| conflict determination and reason | Distinguishes potential, confirmed, unknown. |
| exception/mitigating control/expiry | Tracks exceptions and residual risk. |
| remediation and effective verification | Proves conflict resolution at target. |
| correlationId/review owner | Links events across systems. |

### Illustrative Event

~~~json
{
  "eventType": "IAM_SOD_TOXIC_COMBINATION",
  "ruleId": "SOD-PAY-001",
  "ruleVersion": 4,
  "identityId": "IAM:ID-MINH-88",
  "capabilities": [
    "vendor.bankAccount.write",
    "payment.release"
  ],
  "scope": {
    "legalEntity": "LE-B",
    "tenant": "tenant-b"
  },
  "accessPaths": [
    "SaaS:VendorEditor:direct",
    "IdP:PaymentOperators:inherited"
  ],
  "lifecycleState": "ACTIVE",
  "assessment": "CONFIRMED_CONFLICT",
  "decision": "BLOCK_NEW_GRANT",
  "rulePolicyVersion": "sod-catalog-2026-v4",
  "observedAt": "2026-12-01T09:31:00+07:00",
  "correlationId": "access-request-771"
}
~~~

This is an illustrative internal schema. Never store passwords, raw access/refresh tokens, cookies, private keys, or MFA secrets; restrict log read access, protect integrity, and enforce retention periods.

### Operational Metrics

| Metric | Meaning |
| --- | --- |
| **Potential/confirmed SoD conflicts** | Conflict counts by rule, risk, tenant, and state. |
| **False-positive review rate** | Are rules overbroad or scope data insufficiently normalized? |
| **Unknown/incomplete coverage rate** | How many principals/entitlements cannot yet be certified clean? |
| **Blocked toxic grant attempts** | Requests blocked pre-grant by preventive SoD. |
| **Runtime DSoD violation attempts** | Self-approvals or actions blocked by PEPs. |
| **Unauthorized SoD side effects** | Conflicting operations that actually completed against policy. |
| **Mover toxic overlap duration** | How long old/new permissions overlapped after role transfer. |
| **Residual access after Leaver** | Permissions still usable past cutoff. |
| **Exception count and overdue rate** | Expired exceptions or those lacking compensating controls. |
| **Compensating-control effectiveness** | Evidence that independent controls detect/block risk. |
| **Policy/version drift** | Applications still running outdated rules. |
| **Time to verified remediation** | Time from conflict detection until effective access is remediated. |

**Do not use "0 conflicts" as the sole KPI.** The system might simply lack sufficient source collection. Separate **legitimately blocked conflicts**, **open conflicts requiring action**, **controlled risk exceptions**, and **actual violations**.

## 26. Practical Scenarios

### Scenario A — Two Roles in Different Tenants

**Context:** Lan holds VendorEditor in tenant A and PaymentReleaser in tenant B; no cross-tenant admin rights appear in inventory.

**Question:** Should this automatically be treated as toxic?

**Guidance:** Insufficient evidence. If the rule requires same tenant, check whether scopes intersect. Verify trusts, role assumptions, and real cross-tenant reachability before concluding.

### Scenario B — Mover Retains Old Access

**Context:** Minh transfers from Procurement to Treasury. IAM approved PaymentReleaser, yet the SaaS app retained VendorBankEditor due to a connector failure.

**Question:** What is the risk and priority action?

**Guidance:** Effective overlap creates a toxic combination within the same legal entity. Apply a guard blocking conflicting rights, revoke old rights, and verify at the target; do not mark Mover complete based on desired state alone.

### Scenario C — Self-Approval via Another Admin Account

**Context:** Lan creates an invoice using a normal account, then opens admin-lan to approve the same invoice; both accounts link to one IAM identity.

**Question:** Is this a DSoD violation?

**Guidance:** Yes, if policy forbids creator self-approval. Compare actors by stable identity; do not compare only usernames or uncorrelated issuer claims.

### Scenario D — One Role Contains Both Permissions

**Context:** Role FinanceAllActions includes vendor.bankAccount.write and payment.release. The SoD checker compares only pairs of **role names**, so it reports no conflict.

**Question:** Where is the flaw?

**Guidance:** Analyze **role-to-action mappings**, effective permissions, and scopes. A single role can be inherently toxic.

### Scenario E — Two-Stage Quorum by the Same Person

**Context:** Workflow requires independent Manager and Security approvals. Both tasks are completed by one person across two accounts.

**Question:** Does this count as quorum = 2?

**Guidance:** No, when policy requires two independent individuals. Correlate to the same IAM identity and evaluate SoD by underlying natural person.

### Scenario F — Alternating JIT to Bypass Controls

**Context:** An admin cannot activate VendorEditor and PaymentReleaser concurrently, yet activates VendorEditor to change bank details, deactivates it, then activates PaymentReleaser to transfer funds.

**Question:** Why is session-based active SSoD insufficient?

**Guidance:** The transaction chain can proceed even without simultaneous role activation. Per-vendor/transaction-history DSoD, independent checks, or duty separation is required.

### Scenario G — Workload With a Self-Approval Path

**Context:** Payment service holds permission to send payout orders. A deployment bot can edit service code and sign inbound approval messages.

**Question:** Should SoD consider workloads?

**Guidance:** Yes. Assess trust boundaries, who controls code/credentials, approval verification sources, and actual machine permissions—not only HR roles.

### Scenario H — Non-Expiring Exception

**Context:** Finance granted an exception letting one person hold two conflicting rights due to staffing shortages; there is no endAt and the holder reviews their own logs.

**Question:** Why is the compensating control weak?

**Guidance:** No expiry, no independence, and unmeasured residual risk. Require independent approval, narrow scope, time bounds, monitoring, and substantive post-review.

### Scenario I — PDP Timeout, API Approves Anyway

**Context:** The API cannot read creatorIdentityId due to a datastore timeout, yet returns Permit because the User holds InvoiceApprover.

**Question:** What is the risk?

**Guidance:** The system skips a mandatory DSoD condition when data is missing. Do not perform the approval, log the error/Indeterminate outcome, and retry once sources recover.

### Scenario J — SCIM Removal Does Not Invalidate Tokens

**Context:** A Leaver is removed from the PaymentReleaser Group via SCIM; an old JWT still holds payment.release scope and the API validates offline.

**Question:** Have the conflict and residual privilege been stopped?

**Guidance:** Not necessarily. Inspect the Resource Server, token TTL, revocation/policy lookup, and effective access; do not infer security from SCIM PATCH success.

### Scenario K — Two Workers Granting Simultaneously

**Context:** Worker 1 checks before granting VendorEditor; Worker 2 checks before granting PaymentReleaser. Each sees the User lacking the opposing permission, and both grants succeed.

**Question:** Where is control needed?

**Guidance:** Serialized/atomic constraints or version guards with re-evaluation, alongside runtime PEPs and continuous detection to prevent write skew.

## 27. Self-Check Questions

**1. Does "toxic combination" mean a single role is always dangerous?**

No. It generally describes a combination of capabilities creating risk given rules, scope, and context; a single sensitive permission can still be risky under separate privileged-access review.

**2. How do SSoD and DSoD differ?**

SSoD prevents **holding/assigning** conflicting rights concurrently; DSoD prevents **combining their use on the same transaction, session, or context** even when the user may hold the roles.

**3. Why evaluate capabilities rather than only role names?**

Because different roles may grant identical permissions, and a single composite role may contain an entire toxic set.

**4. Are two conflicting roles in two tenants always toxic?**

Not automatically. Check the rule's overlap conditions and actual cross-tenant/delegated reachability.

**5. Can an employee self-approve an invoice they created using another admin account?**

Not if DSoD forbids it. SoD must use stable identity correlation across accounts.

**6. Why do Mover events frequently introduce toxic combinations?**

Because old rights may remain unrevoked while new rights are granted, causing privilege accumulation and effective overlap.

**7. Is a pre-grant SoD check enough if an app also has local admin roles?**

No. Observed/effective access, connector coverage, and runtime PEPs in the app are needed.

**8. Does removing a SCIM Group after Leaver immediately invalidate an old JWT?**

Not by default. Self-contained access tokens or app sessions may stay valid depending on Resource Server design.

**9. Why doesn't JIT completely replace DSoD?**

One person can activate two roles at different times to complete a conflicting transaction chain; per-transaction/history constraints are needed.

**10. Must a toxic rule always be a pair of two permissions?**

No. It can be a set of three or more capabilities, requiring accurate condition modeling to avoid false positives.

**11. When a role inventory source misses a page, may you report No Conflict?**

No. That is an incomplete/unknown state; fix data collection or add controls.

**12. What should a valid SoD exception include?**

Rule, subject, scope, rationale, independent approvers, start/end, risk mitigations, owner, audit, and expiry verification.

**13. Why must one not self-audit transactions one had authority to trigger?**

Because the compensating control lacks independence and can be manipulated; an independent reviewer/mechanism able to detect/block is needed.

**14. Does a conflict count of 0 prove safety?**

No. Assess coverage, policy currency, source data, and indirect paths; 0 may simply reflect scanner blind spots.

**15. How should the system act when the invoice creator cannot be read?**

Never automatically allow a DSoD-protected approval. Block the action, classify the error, audit, and restore the data source.

**16. Why can two grant jobs create a toxic state even when both checked first?**

Write skew/race: each job checked before the opposing role existed; atomicity/serialization or version guards with re-checks are required.

**17. Can service accounts participate in SoD?**

Yes. Workloads with sensitive capabilities and trusts/credentials enabling conflicting chains must be governed by owner, code controls, and approval provenance, not HR users alone.

**18. Does a clean IAM SoD report replace runtime testing?**

No. Apps have local roles, direct grants, or stale tokens/sessions; enforcement points and effective rights must be tested.

## Takeaways

- A **toxic combination** is a risky combination of permissions or capabilities relative to **business process, principal, resource, tenant, timing, and transaction relations**—not merely two role names in a catalog.
- **SSoD** blocks concurrent assignment/holding of conflicting access, while **DSoD** blocks combining them on the same transaction or session. Combinations can involve **two or more capabilities**, including indirect access.
- Evaluate **effective permissions** across nested Groups, inherited roles, local ACLs, service principals, trusts, role assumptions, JIT/PAM, and unexpired sessions/tokens; never infer No Conflict from IdP/SCIM alone.
- **Joiner** requires pre-grant SoD and start-date gating; **Mover** requires revoking old access before or in controlled coordination with new grants; **Leaver** requires blocking every path within policy bounds and preventing old job retries; **rehire** must not restore historical grants.
- **RBAC/ABAC/PBAC, IdP/SSO, SCIM, IAM/IGA, PAM, PIP/PDP/PEP** carry distinct responsibilities: policy decisions matter only when applications genuinely **enforce** them on transactions/resources.
- SoD exceptions must have **narrow scope, independent approval, expiry, compensating controls, and audit**; break-glass never means auto-Permit upon system failure.
- **Rule catalogs, sourceVersion/effectiveAt, overlap testing, idempotent remediation, readback, monitoring, and desired–observed–effective reconciliation** form the foundation to curb toxic combinations and residual access across the entire IAM identity lifecycle.
