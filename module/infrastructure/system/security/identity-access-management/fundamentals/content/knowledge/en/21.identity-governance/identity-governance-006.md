# Entitlement Catalog

## 1. Why does identity governance need an entitlement catalog?

A manager receives a request to grant the group `APP_CRM_EXT_L3_S`. Looking only at the group name, they struggle to know what the user will be able to do, on which data, in which environment, and at what risk level. If they approve anyway, that decision rests almost entirely on trusting the requester.

An **entitlement catalog** is a governed directory of access permissions and requestable access objects. It connects technical identifiers on target systems with business meaning, owners, scope, risk level, request conditions, approval workflows, and provisioning or revocation methods.

For example, a catalog entry might explain that the group above means "Export customer data for the Southern region on CRM production," reserved only for certain tasks, requiring data owner approval, and mandatory time limits.

In identity governance, an entitlement catalog supports three interrelated decisions: **what permissions exist**, **who has a valid basis to receive them**, and **whether granted permissions remain appropriate**. The catalog does not itself decide or enforce every access request; it provides governed context and metadata for those workflows.

## 2. What is an entitlement and how can it be represented?

An **entitlement** can be understood as a unit of access granted and governed within a system. Depending on the application, it may be represented by a permission, role, group, resource right, or another access linkage.

| Entity | Example | What must be clarified in the catalog |
| --- | --- | --- |
| Permission | `invoice.approve` | Which actions it permits and under what conditions? |
| Application role | `invoice_approver` | Which permissions does the role contain? |
| Group membership | CRM group member | Does the group grant permissions directly or via another role? |
| Resource entitlement | Read data store for unit A | What are the specific resource, tenant, and scope? |
| Business role or access package | Customer support representative | Which technical entitlements does the package contain? |

These entities can coexist in one catalog, but must be categorized with clear relationships. A single permission and a bundle containing multiple roles should not be treated as equivalent merely because both have a "request" button.

Application accounts, software licenses, and entitlements are also not automatically the same thing. A license may be a prerequisite to use a product; permissions to read, export, or delete data still require separate control. The catalog can reference those prerequisites without conflating them with authorization rights.

### An entitlement catalog differs from a list of who holds access

The catalog describes **permissions**. Assignment lists describe **links between identities and permissions**, such as a person being granted a role for a period. Target observations describe **what is currently seen**.

```text
Catalog entry:
    What is Southern customer export permission, who owns it, under what conditions is it granted?

Assignment:
    When was person-1842 granted this permission, and under which request?

Observed access:
    Does person-1842's CRM account currently hold the corresponding membership?
```

These three datasets must be linkable, not merged into an unmanageable single record. An entitlement can exist in the catalog even if no one has been granted it yet; conversely, a permission actively in use may not yet be fully governed in the catalog.

## 3. Identifying permissions accurately

### 3.1. Use stable identifiers, not display names

Role or group names can be changed to make them more readable. If the catalog uses display names as unique identifiers, renaming can create duplicate records or break links to approval history.

A record typically needs both a **catalog ID** and the **native identifier on the target system**. Identification context may also include system, tenant, environment, object type, and scope.

```text
catalogId: ent-CRM-0042
application: crm-production
tenant: company-a
nativeObjectType: group
nativeObjectId: grp-314
displayName: Export Southern Customers
scope: region:south
```

Two groups with the same name in two different tenants are not the same entitlement. An admin role in a test environment should also not be mistakenly mapped to a same-named role in production.

If the native object is deleted and recreated with the same name, verify the new identifier and permission meaning. Do not automatically reconnect history just because names match. Native ID reusability varies by target system; integrators must understand this behavior and track lifecycle or additional distinguishing markers when needed.

### 3.2. Preserve scope and condition semantics

The `customer.export` permission in unit A differs from that permission organization-wide. The catalog must distinguish actual scope rather than merely adding "unit A" to the description while the technical group grants global access.

For systems supporting parameterized permissions, the permission definition can be managed alongside valid scope values instead of creating a separate entry for every small resource. Validate parameters on the provisioning service and enforcement point; never trust a scope arbitrarily submitted by a browser.

In ABAC, a permission may depend on attributes or dynamic policies. The catalog should describe actions, resource domains, and relevant policies rather than forcing every context-evaluated outcome into a static permission.

## 4. Required content in a catalog entry

### 4.1. Business meaning and impact

Descriptions must help approvers understand what recipients can do, on which data, and what significant consequences follow. "Grant CRM access" or "Tier 3 group" is usually insufficient.

A good description might read:

> Allows exporting customer lists for the Southern region from CRM production to perform assigned reconciliation duties. Exported data may contain contact information. This permission does not include modifying customer profiles or exporting data for other regions.

Limits in the description must match actual technical mechanics. If the mapped group also allows modifying data or global exports, fix the mapping or the description and re-assess risk; do not maintain a readable yet inaccurate description.

### 4.2. Owners and responsibilities

An entitlement often involves multiple governance roles:

| Responsibility | Example duties |
| --- | --- |
| Business or data owner | Define purpose, usage conditions, and who should be granted access |
| Application owner | Confirm technical meaning and enforceability at the target |
| IAM team | Manage integrations, workflows, synchronization, and provisioning evidence |
| Information security team | Define risk criteria, segregation of duties conflicts, and related controls |
| Access reviewer | Evaluate remaining validity of assignments within assigned scope |

One individual may hold multiple responsibilities if policy permits, yet it must remain clear who is accountable for which decision. "IT Team" without a designated point of contact and fallback mechanism often leaves entitlements unowned when staff changes.

Catalog owners do not implicitly hold permission to self-grant entitlements. Rights to edit metadata, approve requests, and provision must be properly segregated.

### 4.3. Risk, conditions, and request policy

Risk levels can consider sensitive data, modification or deletion ability, administrative privileges, resource scope, and business impact. A label like `HIGH` is useful only when paired with criteria and workflow effects, such as requiring extra approvals or limiting duration.

Beyond an entitlement's risk label, grant decisions also depend on context: what other permissions the recipient holds, which tenant they belong to, what task it serves, and whether segregation of duties conflicts exist. A relatively narrow permission can still be dangerous when combined with another permission.

Policy fields typically needing clarification:

- Can the permission be requested via self-service portal, or only through a special workflow?
- Who is eligible to request, and are training or prerequisites required?
- Who approves, and how is it handled if the approver is no longer active?
- What is the maximum or default duration, and what is the renewal mechanism?
- Are there segregation of duties conflicts or dependent permissions to check?
- By which event-driven or periodic cadence must the permission be reviewed per policy?

Being eligible to request does not mean granted. Being listed in the catalog also does not make the permission appear on the target application.

### 4.4. Technical mapping and lifecycle

The catalog must connect an entitlement to how it is granted, revoked, and verified at the target: which connector, which object type, which native ID, which scope, and which outcome-verification method.

Recording both the discovery source and last verification timestamp helps distinguish "found" from "understood and approved." Lifecycle state, metadata version, and change history preserve justification when an entitlement changes meaning.

## 5. Example of an entitlement record

The example below illustrates data design in an access governance system, not a mandatory product schema:

```yaml
catalogId: ent-CRM-0042
version: 7
name: Export Southern Customers
description: >-
  Export customer lists for the Southern region from CRM production
  to support approved reconciliation tasks.
applicationId: crm-production
tenantId: company-a
type: GROUP_MEMBERSHIP
nativeReference:
  objectType: group
  objectId: grp-314
scope:
  type: region
  value: south
ownership:
  businessOwner: customer-data-owner
  technicalOwner: crm-platform-owner
risk:
  level: HIGH
  reasons:
    - Allows exporting customer data
requestPolicy:
  requestable: true
  eligiblePopulation: customer-operations-approved
  approvalPolicyId: sensitive-customer-export
  maxDurationHours: 8
  conflictPolicyId: customer-data-conflicts
fulfillment:
  connectorId: crm-connector
  grantOperation: addMembership
  revokeOperation: removeMembership
  verificationMethod: targetMembershipReadback
lifecycle:
  state: ACTIVE
  lastVerifiedAt: '2030-04-12T08:00:00Z'
```

The eight-hour duration and policy names are illustrative choices. They must be determined by the organization based on actual needs and enforcement capability.

This record leads to several design requirements: group `grp-314` must genuinely restrict to that region; the approval policy must exist and be protected; the system must be able to revoke upon expiration; and reading back membership does not by itself prove every open session lost export rights.

If the application does not support region restriction via this group, the `scope` field in the catalog cannot create that restriction. The gap between description and enforcement must be resolved before publishing the entitlement for users to request.

## 6. Building and maintaining the catalog

```mermaid
flowchart LR
    A[Discover from target system] --> B[Normalize identifiers]
    B --> C[Enrich descriptions and owners]
    C --> D[Assess risk and policy]
    D --> E[Verify mapping and approve]
    E --> F[Publish requestable scope]
    F --> G[Sync and review changes]
    G --> H[Deprecate new grants or retire]
```

### 6.1. Discovery and ingestion

Connectors can enumerate roles, groups, or permissions on target applications. Initial ingested data is often just technical IDs, names, and a few attributes—insufficient to call it a fully governed catalog.

Newly discovered objects should be kept in a state requiring classification or verification. Do not automatically publish every new group as requestable. Operational, privileged, or nested groups may carry impacts far beyond their names.

Distinguish authoritative sources by field. The target system may be authoritative for native IDs and technical permission sets, while business owners are accountable for descriptions, purpose, and grant conditions. Synchronization should not overwrite approved descriptions with empty technical strings from connectors.

### 6.2. Normalization and deduplication

Identify records pointing to the same native object, confusing names, or unclear mappings. Do not merge solely because names look similar; compare tenant, environment, native ID, and permission semantics.

Conversely, two distinct technical permissions may be presented together in one business package. In that case, explicitly model the containment relationship rather than erasing traces of component entitlements.

### 6.3. Verification before publishing

Accountable parties must confirm the description, scope, owner, risk level, and grant/revocation mappings. For sensitive permissions, inspect indirect paths such as nested groups or roles containing other roles.

Separate **governed in catalog**, **visible to users**, and **requestable**. An administrative entitlement may need tracking and review without appearing in the regular request portal. Hiding from the portal is also not a control that blocks granting via APIs or other admin tools.

### 6.4. Syncing and detecting semantic changes

The catalog must be maintained when names, component permissions, scope, owners, or provisioning methods change. In particular, an existing group retaining its old name while gaining global data export rights increases risk across every existing assignment.

Do not check merely whether "the record still exists." Monitor meaningful permission changes and trigger re-evaluation when needed. Expanding scope or adding privileges may require re-approval, assignment reviews, and policy updates.

If a connector temporarily fails to read a group list, do not assume all permissions disappeared and auto-delete catalog entries. Distinguish source errors, missing data, and genuinely deleted objects through sync contracts and appropriate evidence.

## 7. Using the catalog in request and provisioning workflows

A basic workflow consists of these steps:

1. The requester selects an entitlement and scope from the allowed set, providing justification and needed duration.
2. The system verifies identity, request eligibility, entitlement status, segregation of duties conflicts, and duration limits.
3. Authorized personnel or policies decide based on the corresponding description and permission version.
4. The provisioning system applies the controlled mapping to the right account and target system.
5. The system verifies the outcome and stores links connecting the assignment to the request, approval, and catalog version.
6. Upon expiration or loss of eligibility, revocation and verification workflows are triggered.

Fields like native ID, scope, and connector should not be freely editable by the browser to pick a broader permission. Server-side services must retrieve or validate mappings from authoritative data.

### What happens if the catalog changes after approval?

Suppose version 7 allows only exporting Southern customers, whereas version 8 switches to an organization-wide export group. Do not take an old approval and silently provision the new broader permission.

Requests must reference a version or semantic snapshot sufficient to know what was approved. Before provisioning, the system checks whether the entitlement remains valid and whether mappings changed significantly. If so, handle per policy—such as requiring re-approval or applying the older allowed mapping—rather than blindly picking the latest version regardless of content.

Versioning also helps during revocation: one must know which technical link was actually granted. If the current mapping changed, calling revoke using only the new record might leave the old membership behind.

## 8. Using the catalog for access reviews and audits

Reviewers need enough context to decide retain or revoke, including entitlement meaning, scope, risk level, grant source, owner, and assignment basis. Showing only a long group code easily leads to bulk approvals without understanding impact.

Effective permissions can stem from multiple paths: direct grant, nested group membership, business role, or access package. The catalog should help explain those paths while the permission-calculation engine applies the application's actual semantics. Removing one direct assignment does not guarantee access is gone if another role still grants it.

For example, a reviewer decides to revoke customer export access. Remediation must find remaining active grant paths within the targeted scope and verify the outcome. If only one group is removed while access remains via another role, the review decision has not met its objective.

For audits, catalog history answers what a permission meant at approval time, who edited descriptions or mappings, and which version approvers relied on. The current catalog cannot reconstruct a past decision if change history was lost.

Recent usage data can add context during reviews, yet "no observed usage" does not prove a permission is unneeded. Some tasks occur infrequently, and telemetry may lack full coverage. Combine business justification with observed data.

## 9. Deprecating and retiring entitlements

An illustrative lifecycle may include:

| State | Governance meaning |
|---|---|
| `DISCOVERED` | Discovered, not yet fully verified |
| `DRAFT` | Adding description, owner, and policy |
| `ACTIVE` | Approved for management under corresponding policy |
| `DEPRECATED` | Restricting or halting new grants; handling existing assignments |
| `RETIRED` | Ended usage under verified conditions; retaining required history |

State names matter less than clearly defined state transitions and actual effects. `ACTIVE` does not necessarily mean everyone sees or can request that permission.

When an entitlement is replaced, identify the successor entitlement, permission equivalence, and how old assignments are handled. Do not migrate automatically if the new permission is broader or carries different conditions without approval.

Marking `DEPRECATED` or `RETIRED` in the catalog does not automatically remove access on the target application. Separate revocation or migration jobs, readback, and error handling are required. Conversely, deleting catalog records prematurely can erase info needed to revoke and explain grant history.

## 10. Protecting the catalog as security-control data

The catalog directly influences authorization decisions. If someone can flip `requestable`, lower risk levels, edit approvers, or point a native ID to an admin group, they can manipulate the entire workflow without directly assigning themselves a role.

Segregate metadata modification rights, enforce version control, and log meaningful changes. Depending on policy, sensitive edits require independent review; someone requesting access should not be able to edit eligibility conditions so their own request passes.

Logs should capture who changed what, which field changed, prior and new versions, justification, and approval basis. Protect connectors and mapping metadata too; connector credentials do not belong in published catalog contents.

Visible catalog information also needs user-scoped visibility. The catalog may contain sensitive system names or privilege descriptions inappropriate for broad disclosure. Controlling view rights is necessary, though it does not replace server-side request and provisioning controls.

## 11. Common errors and quality metrics

| Error | Consequence | Appropriate approach |
| --- | --- | --- |
| Using raw technical names as descriptions | Approvers do not understand impact | Add actions, data, scope, and purpose |
| Merging by name, ignoring tenant or environment | Provisioning wrong target object | Use contextual identifiers and check native IDs |
| Auto-publishing all newly discovered permissions | Sensitive permissions become unintentionally requestable | Include classification, verification, and approval steps |
| Writing narrow scope while mapping grants broad access | Catalog creates false sense of security | Verify limits at the enforcing system |
| Not tracking component permissions of a role | Role keeps name while expanding privileges undetected | Track semantic changes and re-evaluate assignments |
| Applying old approval to new broader mapping | Users receive unapproved access | Bind versions and re-check pre-provisioning |
| Deleting entitlements to retire them | History lost; target assignments may persist | Use lifecycle states and revocation workflows |
| Inactive owners | Requests and reviews stall | Establish ownership transfer and alerting mechanisms |

Useful metrics include the percentage of entitlements with active owners, satisfactory business descriptions, verified scopes, tested grant/revocation mappings, and data verified within policy-defined intervals. Also track unclassified permissions, deprecated entitlements still holding assignments, and unassessed technical changes.

Every metric requires a clear denominator and scope. Measuring only integrated applications can hide ungoverned systems in reports; clearly state coverage alongside gaps.

## 12. Self-check with a practical scenario

An employee needs to export Southern customer data for a reconciliation shift. The catalog has a group named `CRM_EXPORT`, an unconfirmed owner, and the latest sync shows the group can export all regions.

Do not simply rename its display label to "Export Southern Customers" and publish it. Verify actual permissions, select or build a mapping with the proper scope, confirm the owner, set request and approval policies, test expiration revocation, and only then permit use through the workflow.

After granting, the assignment must trace back to the approved entitlement and version. If the technical group later changes meaning, the system must detect and handle that change. During reviews, accountable personnel must see current access and all relevant grant paths, not just a readable label.

An entitlement catalog delivers value when it turns obscure technical objects into permission units with **accurate identification, clear semantics, accountable owners, and enforceable governance workflows**. Its quality shows in accurate grant and revocation decisions, not merely in the count of imported records.
