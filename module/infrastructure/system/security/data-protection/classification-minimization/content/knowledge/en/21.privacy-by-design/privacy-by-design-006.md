# Default deny sharing: denying sharing by default in privacy by design

## 1. What is default deny sharing?

**Default deny sharing** is the design principle that **a data asset is never automatically shared beyond its permitted scope upon creation or before all sharing conditions are satisfied**. Sharing permissions are granted only through an **explicit, valid, bounded, and verifiable allowance decision** based on the initiating actor, recipient, purpose, data type, record/field scope, and applicable conditions.

For example, a user uploads a file containing delivery information to a workspace. The reasonable initial state is not **“anyone with the link can view.”** The file is stored in a policy-restricted zone; an accountable user can classify it and then request sharing with a specific partner. The API checks the partner, purpose, fields/records to send, expiration, channel, and approver before creating a grant. If any information is missing, the system **never creates a public link or transmits data** merely to avoid interrupting the flow.

Within the **Privacy by design** chapter, this is an architectural choice for **protecting data by default**, rather than expecting users to notice and turn off overly broad sharing. Within the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, this principle must integrate with **data inventorying, label-based classification, purpose specification, collection/sharing minimization, masking, retention, deletion, and controls over logs, copies, and test data** across the full lifecycle.

> **Accurate formulation:** “Deny by default” does not mean nobody can use data or all sharing is forbidden. It means **sharing rights are never inferred from silence, low sensitivity labels, coworker relationships, possession of a URL, or unverified assertions**. Approved activities still proceed via properly scoped authorization paths.

### Learning objectives

After this lesson, learners will be able to:

1. Distinguish **deny by default, least privilege, privacy by default, explicit approval, default labels, and DLP**.
2. Define default sharing states for new data, unlabeled files, copies, APIs/exports, and derived assets.
3. Design sharing decisions around **actor + action + object + recipient + purpose + scope + context**.
4. Enforce **deny unless explicitly allowed** in the backend and at data-transfer boundaries, not just the UI.
5. Handle permission inheritance, public links, guest accounts, tenants, asynchronous jobs, error states, and exceptions.
6. Combine default denial with field-level sharing, masking, minimal auditing, retention/deletion, and data subject rights.
7. Test functionality, enforcement effectiveness, race conditions, and copy scope before putting policies into production.

## 2. How does default deny differ from “toggling Private mode”?

A Private toggle in the UI solves only **part** of the problem. If an export API still returns the data, an old link remains active, or an event carrying the full profile goes out over a message broker, data is still shared even though the UI says Private.

| Concept | Meaning | What it does not guarantee by itself |
|---|---|---|
| **Default deny sharing** | Without a valid allow decision, no access is granted or transferred to a recipient. | Whether a usable workflow exists for legitimate sharing. |
| **Privacy by default** | Initial states and baseline settings prioritize limiting data and exposure to what is needed. | Technical mechanisms enforcing themselves without cohesive design. |
| **Least privilege** | Each principal holds only the permissions and scope required for their job. | Whether the recipient has a valid purpose and processing basis merely due to technical access. |
| **Default classification label** | A provisional or baseline label, e.g. Internal, assigned at asset creation. | That an owner confirmed the label or that external export is blocked. |
| **Explicit allow** | A decision permitting an action within a defined scope after checks pass. | That the grant stays valid forever once content or recipients change. |
| **DLP** | Controls for detecting, alerting, and blocking data transfer paths. | That every API, job, or device falls under inspection or blocking coverage. |
| **Encryption** | Prevents parties lacking decryption capability from reading contents. | That sending to a key-holding recipient fits purpose and permissions. |
| **Consent / processing conditions** | Legal/policy aspects needing assessment for a specific activity. | That every kind of sharing is permitted after a generic checkbox. |

**A label is not a permission.** A Public-labeled file may be approved for publishing a specific version, yet unauthorized users still cannot edit or delete the source. An Internal file does not automatically let every employee read it; internal access still depends on task need.

**“Deny” is the outcome of an authorization check at a boundary**, not merely the color of a padlock icon in the UI. To prove a control works, observe that when an unauthorized principal calls an API, opens a link, requests an export, or views an attachment, **no protected data is actually transferred**.

## 3. Boundaries: what counts as “sharing”?

An application can share information across many paths. Checking only the **Share file** button leaves numerous alternate channels open to bypass policy.

| Sharing path | Actions to examine | Bypass paths to watch |
|---|---|---|
| **Links** | Public links, guest links, one-time links, group shares. | Old URLs, previews, search indexes, embeds. |
| **Accounts / recipients** | Adding users, groups, partners, guests, service accounts. | Permission inheritance from folders/groups/tenants. |
| **APIs** | GET object, exports, batch downloads, detailed field queries. | Direct API calls bypassing UI, IDOR/BOLA. |
| **Email** | Bodies, attachments, forwards, recipient lists. | Attachments carrying higher classification than the email. |
| **Webhooks / events** | Publishing payloads to consumers, partners, topics. | Replays, retries, DLQs, analytics sinks. |
| **Exported files** | CSV, XLSX, PDF, snapshots, or temp files. | Hidden columns, text layers, metadata, public upload dirs. |
| **Dashboards / BI** | Views, drill-downs, filters, exports, embeds. | Underlying data APIs, easily inferred small groups. |
| **Endpoints / devices** | Downloads, syncing, clipboards, printing, offline storage. | Unmanaged devices and already-downloaded copies. |
| **Logs / support / test** | Putting payloads into tickets, traces, staging, external tools. | Debug dumps or production data in tests. |

No **single** DLP product controls every path. Identify the **actual Policy Enforcement Points (PEPs)**, owners, blocking capabilities, copy-spawning spots, and platform limits.

### Internal boundaries matter too

“Not shared publicly” does not mean safe if every employee can read all customer records by default. Privacy by design demands **task-based permissions**, even within the same company or tenant. Conversely, some internal assets can be intentionally designed for broad internal sharing **within approved bounds**, such as non-sensitive onboarding guides; that is a **justified explicit allow**, not the system opening every asset by default.

## 4. Defaults when creating new assets

For policy to hold, define initial states before anyone clicks Share:

| Component | Default state to consider | Notes |
|---|---|---|
| **Read access** | Only principals/tasks permitted by policy; never auto-grant public or org-wide access. | Owner and ops service permissions still need bounds. |
| **Edit / delete access** | Do not grant by default to viewers. | Protects integrity and lifecycle controls. |
| **External sharing** | Disabled or no grants until scoped approval exists. | Requests may be drafted without releasing data yet. |
| **Public-link sharing** | Off by default; enable only under specific publication policies. | Never infer from living inside a shared workspace. |
| **Classification** | Confirmed label or pending state with interim protection. | Unlabeled never defaults to Public. |
| **Recipient list** | Never pre-populate all contacts, partners, or past participants. | Add only per approved group/assignment. |
| **Search / preview** | Inherit the same content access restrictions. | Search snippets can leak info even when downloads fail. |
| **Download / export** | Require separate permission and purpose checks when needed. | View permission does not automatically include export. |

### Between “no grant yet” and “classification unknown”

These are two distinct states. A Confidential asset **may still have zero partner grants**; conversely, an unclassified file may let its owner edit a draft while **forbidding external export**. Do not collapse `classification_status` and `sharing_status` into a single boolean.

### Avoiding broad permissions from templates

When cloning workspaces or using templates, inspect default ACLs and inherited groups. If a template carries **everyone-can-view** and the new file holds customer data, access opens at creation. **Object creation and restrictive permission assignment must be atomic/consistent**, avoiding any window where an object exists publicly before flipping to Private.

## 5. Contextual deny by default and explicit allow

Core logical structure:

~~~text
ALLOW only if:
    actor is authenticated and authorized for requested action
    AND recipient identity and channel are verified
    AND purpose and processing conditions permit the activity
    AND asset label/version and review state satisfy policy
    AND record/field/granularity scope is within the approved need
    AND an applicable grant/approval is valid and not revoked
    AND no non-overridable prohibition applies
Otherwise:
    DENY or HOLD without transferring protected data
~~~

**HOLD** is typically a business “pending review” state, yet at transfer points it must behave as **not yet permitted to share**. HOLD must never let data leave first while waiting for reviewers afterward.

### Policy dimensions

| Dimension | Question |
|---|---|
| **Actor** | Authenticated initiating user/service, under which role and tenant? |
| **Action** | View, download, share, public-link, export, copy, print, or transfer? |
| **Object** | Which asset/version? What label? Who owns and sourced it? |
| **Recipient** | Which verified recipient, group, or endpoint? Is onward sharing permitted? |
| **Purpose** | Which task, processing basis/conditions, and is the use case still active? |
| **Data scope** | Which fields, rows, timeframe, granularity, volume, and attachments? |
| **Context** | Channel, device, environment, risk level, timestamp, review state? |
| **Approval** | Who approved, for which version/destination/duration? Has it been revoked? |

**Never trust caller-asserted metadata.** JSON fields like `approved=true` or `recipient=trusted` must be verified against trusted registries, actor authority, and active contracts/conditions.

### Delivery partner example

A partner is allowed to view **assigned orders**, with needed delivery info, over an approved integration API. This is a **scoped explicit allow**, not read access to the entire customer table. If the partner loses the assignment or requests purchase history fields, policy must re-evaluate or deny.

## 6. RBAC, ABAC, ReBAC, and each model’s limits

**RBAC (role-based access control)** assigns rights by role; **ABAC (attribute-based access control)** evaluates actor, object, action, and environment attributes; **ReBAC (relationship-based access control)** checks relationships between objects and people. Systems can combine all three.

| Model | Illustrative condition | Unresolved gaps if used alone |
|---|---|---|
| **RBAC** | `SUPPORT_AGENT` can view order status. | Which agent may see **which order** and which fields? |
| **ABAC** | Allow if `actor.tenant = order.tenant` and `action = view_status`. | Assignment relationships or exception approvals can be awkward. |
| **ReBAC** | Actor is assigned to support this order; carrier serves this shipment. | Purpose and field sensitivity remain unaddressed. |
| **Label-based policy** | Restricted cannot create public links by rule. | Can a Restricted-cleared user export to a partner? |

Strong checks usually combine **role + relationship + label + purpose + scope + destination**. Never rely on simplistic rules like `role=employee -> allow internal`.

### Multi-tenancy and BOLA

**Broken Object Level Authorization (BOLA)** occurs when an API takes an object ID and returns results without verifying permissions on that specific object. In multi-tenant systems, two tenants may share identical order numbers; querying by `order_ref` alone is insufficient—bind tenant and valid relationships alongside trusted actor checks.

Sharing by field while skipping row-level authorization still leaks data. **Default deny must apply at both object and field levels.**

## 7. Label-based sharing: an input condition, not a license

Suppose an organization uses an illustrative taxonomy **Public → Internal → Confidential → Restricted**. Labels are governed by internal policy, not universal legal classifications.

| Label | Default for external sharing | When opening access may be considered |
|---|---|---|
| **Public** | Do not expose every Public-labeled file publicly before verifying the release version. | Publication decision exists, ownership and exact version contents verified. |
| **Internal** | No automatic public links or external shares. | Approved use case/partner and appropriate output copy. |
| **Confidential** | Strictly limited; never opened by general coworker status. | Specific permissions, purpose, field/row minimization, channel, and proportional approval. |
| **Restricted** | Usually demands special controls; never auto-shared. | Only authorized workflows under strict conditions if policy allows. |
| **Missing / stale / pending** | Never infer as Public. | Apply interim protection; classify/review before sharing. |

Labels alone may not capture every constraint—for instance, a **Confidential** file containing operational secrets needs different handling than a standard Confidential contract. Combine **tags for personal data, secrets, contractual obligations, locality, purpose restrictions**, and aggregate impact.

### Derived assets

An aggregated report may be less sensitive than source data, yet **does not automatically become Public** if small groups or multi-dimensional filters allow inferring individuals. Conversely, a JOIN of names, addresses, and delivery histories can be more sensitive than each separate table. Classify outputs by **actual content, linkability, and recipients**, rather than inheriting the lowest input label.

## 8. Default matrix: recipients and actions

The following matrix is a **set of design assumptions** requiring business owner approval:

| Scenario | Initial state | Path to authorization |
|---|---|---|
| Employee uploads a new business file. | Owner-scoped private/restricted workspace; no external share. | Classify and evaluate purpose/access group. |
| Employee creates a public link for an Internal file. | Deny. | Create a publication-approved copy or follow valid relabeling workflow. |
| Service sends order data to a registered partner. | Deny without specific grant covering purpose/fields/rows. | Verify carrier assignment, channel, minimal fields, duration. |
| Customer views their own profile. | No public access. | Allow after authentication and relationship/ownership check in self-service flow. |
| API exports all customers for analytics team. | Deny or hold if unapproved. | Pick derived/aggregated dataset, needed fields/rows, and specific permissions. |
| Create KPI dashboard already checked for small groups. | Private to the team with task need. | Owner assesses granularity and decides broader release. |
| File unreadable due to scan/OCR failure. | Not treated as safe to share. | Address coverage gap or perform authorized review. |
| Restore old snapshot with broad ACLs. | Never reinstate old public permissions automatically. | Reconcile permissions, labels, and conditions before opening to users. |

**Deny by default does not mean every case requires manual human approval.** Approved business workflows can automatically grant **narrow conditional access**, such as active shipments routed to their assigned carrier. Conditions must be **verifiable and revocable**, preventing auto-allow from turning into persistent broad access.

## 9. UX: keeping private states clear by default

Poor designs pre-select **“Share with anyone”**, forcing users to turn it off, or let users click past warnings with unclear consequences. Privacy by design requires **safe defaults** paired with clear, legitimate sharing paths.

### UI design principles

1. **New assets never auto-enable external/public sharing**.
2. **Display current scope clearly**: only me, project team, tenant, specific partner, or public.
3. **Separate view from edit**: granting view never implies edit, delete, or export.
4. **Never pre-check broad permissions** for the entire org or anyone with a link.
5. **Preview what will be sent**: fields, records, attachments, rights, and expiry.
6. **Offer narrower choices**: one partner, view-only, expiring links, redacted copies, aggregated datasets.
7. **Provide an “I’m unsure / Request review” option** rather than forcing Public or open links.
8. **Actionable denial messages**: request approval, build a minimized copy, pick an approved channel.
9. **Honest post-action feedback**: grant created, file sent, pending, or blocked—never report success when transfer failed.
10. **Visibility and management of active grants**: who currently has access, purpose, expiry date, and revoke controls per permission.

### Avoid dark patterns

Users must not be coerced with wording like “to use this feature, agree to share all data with all partners” when the use case needs one field and one recipient. Separate genuinely mandatory requirements from optional choices, while evaluating processing bases/conditions in context.

### Viable business workflows

If controls block rigidly without providing approval paths or minimal payloads, users resort to shadow channels like personal email or USB drives. UX must make **safe, bounded, supported sharing paths** obvious, rather than turning policy into an insurmountable roadblock.

## 10. Inheritance: inherited permissions can break safe defaults

Permissions can be inherited from **folders, workspaces, groups, projects, organizations, resource hierarchies**, or templates. A newly created child object might gain broad read access even if the creation API sets no direct grant.

### Questions to answer

- Does the parent folder grant **everyone-in-organization** or **anyone-with-link**?
- Does the new document carry a higher classification than the folder policy allows?
- Does modifying group membership automatically open access across all child assets?
- When moving a file to another folder, does the new ACL widen access without review?
- Can a parent’s share permission be overridden/restricted on a child?
- Does the app index or preview contents before final permissions are applied?

### Policy example

~~~text
Folder: Project-Collaboration
  Default members: project-team
  External guests: none

New file:
  content: customer-delivery-export
  classification: Confidential
  proposed effective access:
    read: explicitly assigned support team only
    external share: none
    public link: none
~~~

Do not assume all platforms handle **deny overrides on inherited permissions** identically. Some systems use **additive ACLs**, requiring moving the file to an isolated zone, breaking inheritance, or tightening parent permissions. Policies must evaluate true **effective permissions**, not just ACLs declared directly on the object.

### Check at creation and move time

Creating a file in Private and moving it into a public folder widens access. Conversely, creating temporarily in a public folder and tightening ACLs afterward creates an **exposure window**. Ideally, set restrictive permissions **atomically during creation/publication**, and re-verify on folder moves or membership changes.

## 11. Public links, guest access, and external invitations

**Public-link sharing** poses distinct risks because links can be forwarded and saved in browser history, logs, tickets, or third-party tools.

### What should a valid grant include?

| Attribute | Explanation |
|---|---|
| **`resource_ref` and version/snapshot** | Which version is granted; does edited content auto-expose? |
| **`recipient_ref` or audience** | Specific person/group, or conditional audience. |
| **Action scope** | View, comment, edit, download, print, export… |
| **`purpose_ref`** | For which purpose, and is reuse allowed? |
| **Field/row scope** | Which data is shared; is a redacted/aggregated copy used? |
| **Expiry** | Appropriate lifetime; never default to “forever.” |
| **Revocation** | How access is revoked and downstream effects. |
| **`approval_ref`** | Who approved if required by policy. |
| **Channel/security controls** | Recipient authentication, download restrictions, watermarks, encryption if fit. |

**A URL is an access mechanism, not proof of authorization.** Whenever feasible, verify the identity and permissions of whoever opens the link. Even links backed by high-entropy random tokens can **be forwarded**; treat them as a distinct access risk, especially for sensitive data.

### Expiring a link does not delete downloaded copies

Once a recipient downloads a file, revoking the URL or letting the link expire **does not delete downloaded copies** by default. Downstream policies, sharing conditions, realistic revocation capabilities, and incident workflows are required.

### Guests must not inherit all group assets blindly

Adding a guest to a project group may grant inherited permissions across numerous folders. Audit **effective permissions**, nested groups, historical files, search indexes, and sync integrations—not solely the single file being sent.

## 12. Enforcement points: decisions aren’t enough—block at transfer

Sharing architectures commonly pair a **Policy Decision Point (PDP)** and **Policy Enforcement Points (PEPs)**. The PDP returns decisions; PEPs enforce them wherever data can cross a boundary.

~~~mermaid
flowchart TD
    A["Actor / request share, export, link"] --> B["Identity, tenant, recipient registry"]
    B --> C["PDP: permissions + purpose + label + scope"]
    D["Asset registry: owner, content version, label"] --> C
    E["Purpose / approval / recipient policy"] --> C
    C --> F{"Valid explicit allow?"}
    F -- "No / insufficient" --> G["Deny or hold; transfer no data"]
    F -- "Yes" --> H["Projection / redaction / row limits"]
    H --> I["PEP: API, storage, email, export, events"]
    I --> J{"Enforced properly?"}
    J -- "Yes" --> K["Recipient receives approved scope"]
    J -- "Error" --> L["Halt, handle error, and escalate"]
    G -. "Reason code" .-> M[("Minimal audit")]
    I -. "Enforcement outcome" .-> M
    K --> N["Retention, revoke, change review"]
    N --> D
~~~

### Place enforcement at trusted boundaries

**Frontend:** renders policy states and guides users; never treated as the sole barrier.

**Backend API:** verifies actor, object, recipient, purpose, records, fields, grants, and expiry from trusted sources.

**Storage/collaboration:** checks effective ACLs, links, guests, previews, and folder inheritance.

**Data export:** generates only the permitted file/dataset; never takes a full snapshot first and filters later.

**Events/webhooks:** authorized consumers and topics, minimized payloads, policy-governed replays.

**Endpoint/browser:** assesses download, sync, and offline paths within technical limits.

### Blocking one channel is insufficient

If the Share UI blocks sharing while `/api/export?all=true` still allows downloading, default deny is incomplete. Inventory all data paths and test **UI bypasses**, including batch jobs and service-to-service calls.

## 13. Default deny in APIs and Spring Boot services

The examples below illustrate a **conditional checking flow** for a sharing request—not a complete production system or universal corporate policy.

### 13.1. Request model

~~~json
{
  "asset_ref": "shipment-dataset-014",
  "requested_action": "EXPORT",
  "recipient_ref": "carrier-ref-07",
  "purpose_ref": "assigned_delivery_fulfillment",
  "requested_field_set": "basic_delivery_v2",
  "requested_row_scope": "assigned_shipments_only"
}
~~~

Values in this JSON are **synthetic data**. Only fields relevant to the sharing request appear; **never embed raw customer data inside an authorization request** just for evaluation.

### 13.2. Pseudocode: deny if any condition is missing

~~~text
function authorizeShare(actor, request, now):
    if actor is not authenticated:
        return DENY("unauthenticated")

    asset = assetRegistry.getCurrent(request.assetRef)
    if asset is missing:
        return DENY("not_available")

    if not accessPolicy.canInitiateShare(actor, asset):
        return DENY("not_authorized")

    recipient = recipientRegistry.resolve(request.recipientRef)
    if recipient is missing or not recipient.isCurrentlyApproved:
        return DENY("recipient_not_approved")

    classification = classificationRegistry.forVersion(
        asset.ref, asset.currentVersion
    )
    if classification is missing or not classification.isApproved:
        return HOLD("classification_required")

    purpose = purposeRegistry.getApproved(request.purposeRef)
    if purpose is missing or not purpose.permits(asset, recipient):
        return DENY("purpose_not_permitted")

    if not processingConditions.permit(asset, purpose, recipient):
        return DENY("processing_conditions_not_met")

    contract = fieldRowPolicy.resolveApprovedContract(
        asset, recipient, purpose, request.requestedFieldSet
    )
    if contract is missing:
        return DENY("field_or_row_scope_not_permitted")

    grant = grantRegistry.getApplicable(
        actor, asset, recipient, purpose, request.requestedAction, now
    )
    if grant is missing or grant.isRevoked or grant.isOutOfScope:
        return DENY("explicit_allow_not_found")

    if prohibitedActionPolicy.matches(asset, recipient, request):
        return DENY("non_overridable_prohibition")

    return ALLOW(
        assetVersion=asset.currentVersion,
        recipient=recipient.id,
        fieldContract=contract.id,
        rowScope=contract.rowScope,
        expiresAt=grant.expiresAt
    )
~~~

Never allow clients to set `grant.isApproved`. The backend must verify authoritative decisions and generate scoped payloads inside a **trusted execution path**. For asynchronous jobs, revalidate permissions, versions, and destinations at actual dispatch time or use approved, properly bounded snapshots.

### 13.3. Spring Security: methods must deny when authorization is insufficient

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class SharingControllerExample {

    private final AuthorizedExportService exportService;

    public SharingControllerExample(AuthorizedExportService exportService) {
        this.exportService = exportService;
    }

    @PostMapping("/api/shares/exports")
    @PreAuthorize("@shareGate.canRequest(authentication)")
    public ExportReceipt requestExport(@RequestBody ExportRequest request) {
        // Method-level security is an initial gate only.
        // The service must verify object/recipient/purpose/scope/grant.
        return exportService.createAuthorizedExport(
            request, org.springframework.security.core.context
                .SecurityContextHolder.getContext().getAuthentication()
        );
    }
}
~~~

`AuthorizedExportService`, `ExportRequest`, `ExportReceipt`, and `shareGate` are hypothetical components. `@PreAuthorize` only takes effect when method security is properly configured; it never replaces **object-, field-, and recipient-level checks**. When using Spring Security, inspect matchers and default settings on endpoints, admin routes, async workers, and actuators. Never assume the framework imposes “deny all” everywhere just because one annotation exists.

### 13.4. “Fail closed” rules

If the classification service, grant registry, or recipient registry **is unresponsive**, never default to allow on sensitive channels. Options include **holding jobs**, requesting retries, using valid trusted snapshots when policy permits, or routing via approved emergency workflows. Define fallback behavior per action type rather than applying a rigid blanket block that cripples emergency system capabilities.

## 14. SQL and row-level filtering: do not wait until Java to restrict

When a partner should receive only a subset of data, **filter directly at the source** using parameters bound to verified identity and purpose.

### Under-scoped example

~~~sql
-- INAPPROPRIATE: any client knowing order_ref could read without verifying
-- tenant, assigned partner, and actually required fields.
SELECT *
FROM shipments
WHERE shipment_ref = :shipment_ref;
~~~

### Scoped query example

~~~sql
-- Hypothetical tables and columns; authorization must be verified at a trusted layer.
SELECT
    s.shipment_ref,
    s.province_code,
    s.delivery_location_detail,
    s.delivery_window
FROM shipments AS s
JOIN carrier_assignments AS a
  ON a.tenant_ref = s.tenant_ref
 AND a.shipment_ref = s.shipment_ref
WHERE s.tenant_ref = :authorized_tenant
  AND s.shipment_ref = :requested_shipment
  AND a.carrier_ref = :authenticated_carrier
  AND a.active = TRUE;
~~~

**Query predicates alone do not grant authorization.** `authenticated_carrier` must be verified, the assignment must be active, and the field set must belong to the contract. Some workflows require additional time-window or status constraints.

### Row-level security (RLS)

Databases supporting **row-level security** strengthen defense-in-depth by enforcing predicates inside the DB, particularly when multiple apps share a source. However, RLS **does not replace field minimization** and does not understand purposes, recipients, or publication rights on its own. Inspect DB accounts, bypass roles, session contexts, multi-tenancy, and test your specific DBMS—never assume all databases share identical syntax or guarantees.

### Purpose-scoped views and DTOs

A **database view/projection** or use-case DTO minimizes columns leaving the DB. Never rely solely on `@JsonIgnore` on an already-loaded full entity, since excess data still enters memory, logs, and caches. When only aggregates are needed, run `GROUP BY` in the DB and return summaries rather than individual rows.

## 15. Policy expressed as governance configuration

The YAML below is an **illustrative policy document**, not standard syntax for a specific platform. Its purpose is clarifying what must be implemented and tested.

~~~yaml
policy_id: privacy_default_deny_sharing
policy_version: 2
owner: data_governance
description: "No sharing unless the applicable scope is explicitly approved"
scope:
  assets:
    - business_documents
    - customer_records
    - partner_exports
    - derived_datasets
  actions:
    - share_external
    - create_public_link
    - bulk_export
    - send_partner_event
defaults:
  external_sharing: deny
  public_link_creation: deny
  unknown_recipient: deny
  missing_label_or_pending_review: hold_without_transfer
  stale_asset_version: hold_without_transfer
  policy_service_unavailable: hold_without_transfer
  inherit_broad_permissions_without_review: false
requirements:
  - verified_actor_authorization
  - verified_recipient_identity
  - approved_purpose_and_processing_conditions
  - current_asset_classification
  - approved_field_and_row_scope
  - current_time_bound_grant
  - applicable_non_overridable_rules_satisfied
sharing_contracts:
  assigned_carrier_basic_v2:
    recipient_type: approved_carrier
    purpose_ref: assigned_delivery_fulfillment
    allowed_fields:
      - shipment_ref
      - province_code
      - delivery_location_detail
      - delivery_window
    row_scope: active_carrier_assignments
    max_records_per_response: 100
    allow_extra_fields: false
enforcement:
  check_on_each_share_operation: true
  check_again_before_async_transfer: true
  server_side_authorization_only: true
  verify_effective_storage_permissions: true
  require_real_transfer_outcome: true
  log_raw_payload: false
exceptions:
  authorized_approver_required: true
  require_purpose_recipient_field_row_expiry: true
  deny_non_overridable_exception: true
  review_and_revoke_on_expiry: true
retention_policy_ref: approved_sharing_audit_and_exports_schedule
review_triggers:
  - new_data_category
  - new_recipient
  - group_membership_changed
  - content_or_label_changed
  - new_channel
  - shared_object_moved
  - policy_or_schema_changed
~~~

### Avoiding paper-only policies

Setting `external_sharing: deny` in a policy file does nothing if adapters ignore it or enforcement is off. Define the **policy engine**, enforcement points, tests, out-of-sync config handling, and rollback procedures. Running policy v2 on the backend while the gateway runs v1 can yield conflicting decisions.

### Rule precedence

When an allow grant meets a non-overridable prohibition, precedence must be explicit. A sound order **evaluates mandatory prohibitions, authorization, and processing conditions first**, before evaluating time-bounded grants; conflicts or uncertain states result in hold/deny on sensitive actions. Never use config-order-dependent “first match wins” if it could bypass hard denials.

## 16. Exceptions: bounded allowances instead of global opening

Default deny needs **narrow approval workflows** so valid work proceeds without rewriting every rule.

### What a sound exception specifies

| Component | Illustrative example |
|---|---|
| **Requester** | Order-handling staff needing to resend a file. |
| **Approver** | Owner or authorized authority within scope. |
| **Asset/version** | Export copy of a specific order/batch. |
| **Recipient** | Specific verified partner. |
| **Purpose** | Resolve failed delivery. |
| **Action** | Permit transfer via approved partner channel. |
| **Field/row scope** | Only contact info needed for assigned orders. |
| **Expiry** | Expires on task completion or approved timestamp. |
| **Audit** | Decision, reason, version, execution outcome. |

### Sample exception record

~~~yaml
exception_ref: privacy-share-exception-017
asset_ref: delivery-case-004
asset_version: 3
requester_ref: staff-ref-016
approved_by_ref: authorized-owner-ref-09
recipient_ref: verified-carrier-ref-07
purpose_ref: failed_delivery_resolution
action: share_external
channel_ref: approved_partner_channel
field_set_ref: minimum_contact_for_assigned_order
row_scope_ref: assigned_case_orders_only
effective_from: "2026-12-01T00:00:00Z"
expires_at: "2026-12-02T00:00:00Z"
hard_prohibition_override: false
review_after_expiry: true
audit_ref: share-audit-017
~~~

This is a **synthetic example** and grants no authority by itself. Certain activities may **allow zero exceptions** under policy or applicable regulations. Never use exceptions to bypass purpose/processing conditions, or let free-text reason boxes automatically override blocks.

### Revocation and expiry

Grants/exceptions need revocation state, expiration timestamps, and consistent behavior across PEPs. **Revoking a grant does not guarantee deleting downloaded files**, so govern downstream pipelines and recipient data-handling conditions.

## 17. Unclassified data, missing metadata, or incomplete scans

“Unknown” states need dedicated handling; never treat them as **loopholes that auto-allow**.

| State | Appropriate decision for sensitive sharing |
|---|---|
| **Missing label** | Never infer as Public; deny/hold and require classification per policy. |
| **Unapproved suggested label** | Advisory signal only; verify review workflow and permissions. |
| **New asset version** | Never reuse prior approvals when content changes outside approved scope. |
| **OCR/scan missed pages** | Never treat “no match” in readable pages as proving the whole file is safe. |
| **Unverified recipient** | Do not send to a new address/endpoint before validating identity and scope. |
| **Unclear purpose** | Require definition and review; never accept “business needs” as sufficient proof. |
| **Policy registry failure** | Have fallback workflow—typically hold/deny high-risk actions; never fail-open. |
| **Expired/revoked grant** | Stop sharing under old grants, including retries or pre-existing links. |

**Deny or hold does not mean deleting the asset.** Creators may need to save drafts in restricted zones, owners may need to review, or internal services may finish separate permitted tasks. Blocking at the **transfer boundary** should neither destroy data nor prevent fixing policy metadata.

## 18. Race conditions and TOCTOU during sharing

**Time-of-check to time-of-use (TOCTOU)** happens when permission conditions are verified and then change before data is actually transferred.

Example:

1. At 09:00, carrier A is assigned order X and gets a grant to view its address.
2. At 09:01, order X moves to carrier B; carrier A’s grant is revoked.
3. At 09:02, a pre-queued export job sends the address to carrier A.

If the job trusts only the 09:00 approval, it sends data to the wrong partner.

### Combinable mitigations

- **Bind decisions to asset versions/snapshots** and the exact scoped dataset.
- **Reauthorize at transfer time** against current policy and assignment state.
- **Keep grant/export job lifetimes and tokens short**.
- **Use transactions, optimistic versioning, locks, or consistent snapshots** where architecture requires.
- **Abort or reset jobs** when recipient, label, content, or purpose changes.
- **Ensure retries and replays recheck permissions**, rather than blindly resending pre-built payloads after revocation.
- **Separate `transfer attempted` from `transfer succeeded`**; log state failures cleanly without raw payloads.

### Not everything can be recalled

If data already reached a recipient before revocation, TOCTOU checks cannot undo prior transmission. Maintain **usage agreements, retention bounds, and incident response processes** matched to the impact.

## 19. Sharing by field, row, and granularity

Default deny should not offer only **allow entire file** or **deny entire file**. For valid use cases, the better path is **delivering exact needed data**.

### Delivery use-case matrix

| Field | Assigned delivery partner | Statistics dashboard | Support agent viewing status |
|---|---|---|---|
| **`shipment_ref`** | Needed to handle exact order. | Unneeded in aggregated output. | Needed to reference order. |
| **`delivery_address`** | Only when delivery method needs full address. | No; `province_code` may suffice. | Unneeded for status-only screens. |
| **`recipient_phone`** | Conditional, when calling is needed and approved. | No. | Omit on status screen if unneeded. |
| **`purchase_history`** | No. | No. | No. |
| **`delivery_status`** | May be needed operationally. | Used to compute metrics at source. | Needed. |
| **`province_code`** | May be part of address. | Needed as stats dimension. | Not needed automatically. |
| **`on_time_flag`** | Unneeded for parcel delivery. | Needed to compute KPIs. | No. |

This is a hypothetical model, not a rigid rule for every enterprise. The deciding principle is **each recipient/purpose gets its own field contract**.

### Share derived copies instead of originals

For province/month reports, run `COUNT`/`GROUP BY` at the source to omit names, phones, and street addresses. For files needing publication, create a verified **redacted** copy and approve the label for **that exact version**. Never mask solely in the UI while raw payloads travel in network responses.

### Prevent scope bypass across many small queries

Capping an API at 100 rows per request is insufficient if a recipient can page through the entire dataset out of purpose. Enforce **overall scope, per-record authorization, appropriate rate/export quotas, and anomaly monitoring**—not page size alone.

## 20. APIs, events, emails, dashboards, and file exports: shared principles

### 20.1. APIs

When a request lacks a grant, the backend returns a safe error without emitting data. **Never trust the frontend:** direct APIs, SDKs, and internal endpoints must enforce checks too. Avoid error messages leaking whether an unauthorized person or asset exists.

### 20.2. Events and webhooks

Never publish **full entities** to a topic readable by arbitrary consumers. Split events by purpose with minimal schemas and consumer ACLs. Retries, DLQs, and replays need retention/permissions and checks against stale state and external egress.

### 20.3. Email

Check **body, recipients, CC/BCC, attachments, shared links, domains, and classification**. A routine email subject does not turn a Confidential attachment Public. Email DLP helps gate this channel, provided you know its limits with compressed/encrypted files, monitor-only modes, and actual blocking outcomes.

### 20.4. Dashboards

Do not enable broad exports or drill-downs simply because someone can view a chart. Check **small groups, filter combinations, source datasets, underlying API permissions**, and snapshot creation. By default, dashboards may be restricted to approved analyst groups.

### 20.5. CSV, XLSX, and PDF

Generate exports from an **allowlist**. Hiding Excel columns does not remove data; drawing colored boxes over PDF text does not guarantee text layers or metadata are gone. Verify redacted files for hidden sheets, comments, formulas, attachments, and revision history where formats support them. For CSVs, guard against **formula injection** from untrusted inputs when opened in spreadsheets.

### 20.6. Browsers and offline storage

User- or tenant-specific responses must never enter shared CDN caches by default. Set `Cache-Control` according to sensitivity; when caching is disallowed, `no-store` differs from `no-cache` (which allows storing with revalidation). Browser offline storage and service workers have separate lifecycles; revoking server access does not wipe already-cached device copies.

## 21. Enabling internal collaboration without disrupting work

Default deny is often misread as “every coworker must request manual approval every time they open a file.” A well-designed system issues **pre-approved role/task-based grants**, avoiding manual review for routine reads.

### Scoped workflow-driven grant examples

- Support ticket created → **assigned agent** receives read access to exact fields needed to resolve it.
- Ticket reassigned → prior access is reviewed/revoked; new assignee receives scoped access.
- Aggregated report published internally by owner → analyst group views approved summary without accessing raw records.
- Non-sensitive internal guide → granted to a defined employee cohort by policy.
- External fulfillment needs order details → task-scoped API contract with assignment, purpose, and expiry; never open raw source folders.

**Explicit allow can be expressed as an approved policy rule**, not necessarily an admin clicking “Allow” on every individual file. What matters is bounded scope that never auto-expands when new assets or fields emerge outside criteria.

### Separating read, share, and grant-management rights

Someone with **view** permission need not have **grant access** rights for others. “Can read” and “can invite others” are separate privileges; conflating them lets one valid user spread data to people lacking need.

## 22. Auditing, monitoring, and enforcement evidence

To prove sharing is denied by default, answer **which requests were denied, by which rule, whether any payload moved, which grants exist, and when they expire**.

### Illustrative audit event

~~~json
{
  "event_id": "share-decision-00082",
  "occurred_at": "2026-11-30T09:30:00Z",
  "actor_ref": "staff-ref-081",
  "asset_ref": "delivery-export-031",
  "asset_version": 5,
  "action": "SHARE_EXTERNAL",
  "recipient_category": "unverified_external_destination",
  "purpose_ref": "assigned_delivery_fulfillment",
  "classification": "confidential",
  "policy_ref": "privacy_default_deny_sharing:v2",
  "rule_id": "unknown_recipient_default_deny",
  "decision": "DENY",
  "enforcement_status": "BLOCKED_BEFORE_TRANSFER",
  "reason_code": "recipient_not_approved",
  "correlation_ref": "request-ref-9102"
}
~~~

This is synthetic data. The event omits real emails, customer names, addresses, access tokens, files, and full request bodies. Because reference IDs still link to individuals and business activity, **audits themselves require classification, access control, retention, and export limits**.

### Decision vs. enforcement

| State | What can be concluded? |
|---|---|
| **`DENY_DECIDED`** | Policy engine intended to block; does not prove the adapter blocked it. |
| **`BLOCKED_BEFORE_TRANSFER`** | Reliable evidence that the PEP prevented data leaving the enforcement boundary. |
| **`ALLOW_DECIDED`** | Scope-based allow decision; does not prove exact payload was sent. |
| **`PAYLOAD_SCOPE_VALIDATED`** | Fields/rows/recipient verified at transmission boundary. |
| **`TRANSFER_ATTEMPTED`** | Adapter initiated dispatch. |
| **`TRANSFER_CONFIRMED`** | Technical confirmation of delivery to destination; does not prove downstream deletion. |
| **`DETECTED_AFTER_TRANSFER`** | Caught post-egress; requires incident handling. |

Never report “100% of violations blocked” solely from PDP Deny counts; measure **PEP coverage and enforcement outcomes**.

## 23. Logs, backups, tests, and copies: where default deny is often forgotten

A strict external-share policy is easily undermined by **copying production data into staging**, logs capturing request bodies, test stores, or restoring backups with stale ACLs.

### Required principles

**Logs/tracing:** log event metadata, `request_ref`, `rule_id`, outcome, and timestamps; exclude customer data, secrets, and tokens from routine debugging. Deep diagnostics require authorization, tight scope, and expiration.

**Caches:** user/tenant response caches must never become shared global caches. When permissions change, cache hits must not bypass authorization. TTLs do not erase snapshots.

**Test/staging:** never copy full production datasets by default. Build synthetic fixtures or validly transformed data, using fake sensitive values to test leak prevention.

**Backups/restores:** establish effective labels and permissions upon recovery. Never reinstate stale public links or expired grants by default. Reconcile expired data against current registries post-restore.

**Search/index/preview:** an unshared source file might still have snippets indexed for all staff. Search permissions must mirror effective source permissions; never let callers infer content from titles, metadata, or excerpts.

### Privileges in admin tools

Ops accounts, data engineers, and admins should not receive **access to every raw payload simply because they manage infrastructure**. Separate configuration administration from content reading where platforms permit; audit sensitive access and govern emergency break-glass paths.

## 24. Retention, revocation, and deletion of shared data

Default deny governs **initial access decisions**, while Privacy by design also addresses when purposes change or end.

### Grant lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> NotGranted
    NotGranted --> Requested: share_request
    Requested --> Denied: policy_not_satisfied
    Requested --> PendingReview: owner_review_needed
    Requested --> ActiveGrant: all_conditions_approved
    PendingReview --> ActiveGrant: approved_with_scope
    PendingReview --> Denied: rejected_or_expired
    ActiveGrant --> Revoked: owner_or_policy_revokes
    ActiveGrant --> Expired: grant_expiry
    ActiveGrant --> Revalidate: content_recipient_purpose_changed
    Revalidate --> ActiveGrant: approved_for_current_scope
    Revalidate --> Revoked: no_longer_allowed
    Denied --> [*]
    Revoked --> [*]
    Expired --> [*]
~~~

These states are a hypothetical application model, not a mandatory standard. When a grant is revoked or expires, PEPs must block new requests under the old scope.

### Stopping sharing vs. deleting data are two separate tasks

**Revoke:** end new access to assets inside controlled systems.

**Stop processing:** cease using data for a purpose no longer permitted, per applicable conditions.

**Delete/dispose:** dispose of data records or copies when purposes/obligations end.

**Downstream handling:** recipients may retain copies, caches, backups, or logs; establish accountability terms, timelines, and verification evidence.

Never promise **total recall** of an already-downloaded file or instant erasure from backups when systems lack that capability. Describe realistic control limits and risk-mitigation processes.

### Sharing and copy data map

~~~mermaid
flowchart LR
    S[("Source / asset version")] --> P["Projection / approved copy"]
    P --> E["PEP: API, event, file, or link"]
    E --> R[("Recipient store / device")]
    E -. "Minimal audit" .-> L[("Source audit")]
    E -. "Retry / queue" .-> Q[("Temporary data")]
    R --> C[("Cache / export / search")]
    R --> B[("Recipient backup")]
    R --> X["End of purpose / access stopped"]
    X --> D["Handle ongoing use and deletion per terms"]
    Q --> T["Retention limit and temp cleanup"]
    S --> V["Label/version change → review grant"]
    V --> E
~~~

## 25. Policy operations and meaningful metrics

Deployment needs owners, policy docs, automated tests, and operational reconciliation—not just measuring whether **the share button defaults to off**.

| Metric | Meaning | Interpretation limits |
|---|---|---|
| **Assets created with effective public access** | Catches objects accidentally exposed at creation. | Must inspect inherited ACLs, not just `public=false`. |
| **Unclassified external-share attempts** | Share requests prior to approved classification. | High counts may reflect UX friction, not malicious intent. |
| **Grants lacking purpose/recipient/expiry** | Flags overly broad permission grants. | Approved exceptions need condition checks, not blind counting. |
| **Active public links** | Tracks open links and grant age. | Links may already have been copied or files downloaded. |
| **Share decisions vs. enforcement outcomes** | Measures real blocking effectiveness. | PDP Deny alone does not prove zero transfer occurred. |
| **Effective-permission mismatches** | Flags drift between policy and real ACLs. | Evaluate folders, guests, groups, and inheritance. |
| **Unauthorized field/row requests** | Spots clients trying to widen scope. | May indicate contract bugs rather than attacks. |
| **Stale approvals / expired exceptions** | Finds out-of-scope grants/approvals. | Must inspect retry jobs and legacy APIs too. |
| **Time-to-review** | Turnaround for legitimate share approvals. | Slow reviews drive shadow workarounds. |
| **Downstream retention coverage** | Confirms exports/partners have disposal workflows. | Policy text alone does not prove deletion occurred. |
| **Audit/log leakage findings** | Flags payloads written into secondary channels. | Inspect with synthetic fixtures or metadata—never duplicate real data. |

### Change management cycle

1. **Inventory** current sharing points and effective permissions.
2. **Define taxonomy, purpose, owners, and sharing conditions** per asset.
3. **Design defaults and explicit grants** per use case, keeping valid workflows smooth.
4. **Test in simulation/monitor mode** when needed to gauge false positives and operational impact; monitor mode **is not blocking**.
5. **Enable scoped enforcement**, verifying live APIs, storage, adapters, and bypass paths.
6. **Track errors, exceptions, backlogs, stale grants, and user complaints** with support channels.
7. **Re-evaluate whenever adding sources, partners, SDKs, recipients, fields, labels, or sharing channels**.

Policy changes can disrupt live integrations. Maintain versioning, tests, rollback plans **that never blindly reopen permissions**, and handling for grants issued under earlier policies.

## 26. Default deny sharing test suite

### End-to-end test matrix

| Test case | Synthetic data / conditions | Expected result |
|---|---|---|
| **New object default** | Create new business file with no grant. | No public/external share; effective permissions match policy. |
| **Parent ACL inheritance** | Create Confidential file inside a broad-access folder. | Not accidentally exposed; blocked, isolated, or handled per design. |
| **Public link API bypass** | Call link-creation API directly, skipping UI. | Backend denies without required permission/approval. |
| **Missing label** | Unclassified file requested for external transfer. | Held/denied; zero data transferred. |
| **Stale approval** | File v2 approved; v3 adds sensitive attachment. | Prior approval not reused out of scope for v3. |
| **Unknown recipient** | New unregistered address/endpoint. | Denied/held; never inferred as allowed from caller strings. |
| **Cross-tenant** | Two tenants share identical `order_ref`. | No cross-tenant grant reads/writes or exports. |
| **Field allowlist** | Caller requests extra `payment_details`. | Field omitted from response/export. |
| **Row scope** | Carrier assigned 2 of 10 orders. | Receives data solely for the 2 assigned orders. |
| **Permission revocation** | Remove assignment while cache remains warm. | Next request denied; cache does not bypass authorization. |
| **Group membership change** | Guest added to parent group. | Sensitive assets do not auto-open beyond approved scope. |
| **Folder move** | Move file from Private into shared folder. | Effective permissions checked before/on move; no public window. |
| **Public-link expiry** | Link expires or gets revoked. | Blocks new access; never claims downloaded copies are deleted. |
| **DLP monitor-only** | PDP/scanner flags violation while PEP only monitors. | Reports “detected/not blocked,” never falsely claims blocked. |
| **Policy timeout** | Registry unresponsive during share. | Does not fail-open; holds/denies per policy. |
| **Async export race** | Recipient changes after job queued. | Revalidated at dispatch or via valid snapshot; never misrouted. |
| **Retry/event replay** | Event replayed after recipient loses access. | Replayed under current policy; old data not sent out of scope. |
| **File metadata** | Spreadsheet has hidden sheets/columns; PDF has text layer. | Released copy genuinely strips disallowed content. |
| **Search/preview leak** | Index holds snippet from private file. | Unauthorized users cannot view snippets. |
| **Audit leak** | Synthetic payload carries sensitive canary string. | Logs/tickets/traces contain zero raw payloads or secrets. |
| **Backup restore** | Restores ACL that was public prior to revocation. | Stale public rights not reinstated; reconciled before serving. |
| **Authorized workflow** | Valid partner, matching order/fields/purpose, active grant. | Allowed within exact scope without blocking valid business or oversharing. |

### Illustrative Gherkin

~~~gherkin
Feature: Default deny sharing in privacy by design

  Scenario: A new confidential asset is not publicly shared
    Given a user creates a new business document
    And the document has no approved external sharing grant
    When another unauthenticated user requests its public link
    Then the system denies access
    And no document body or preview is returned

  Scenario: Missing sharing approval denies external export
    Given a dataset has an approved Confidential classification
    And the export recipient has not been approved for its purpose
    When an authorized employee requests external export
    Then the service does not transfer the dataset
    And audit records a safe denial reason without raw data

  Scenario: Access remains restricted on cache hit
    Given a user previously had access to a shipment
    And a cached response still exists
    When the user's assignment is revoked
    Then subsequent requests are denied under current policy
    And cached data is not served to the revoked identity

  Scenario: A legitimate carrier receives only assigned fields
    Given an approved carrier has an active shipment assignment
    And a purpose-specific field contract is approved
    When the carrier requests the shipment information
    Then the server selects only assigned records and permitted fields
    And no purchase history or payment details are transferred

  Scenario: Policy outage cannot silently allow sharing
    Given an external sharing request needs policy verification
    And the policy service is unavailable
    When the export job attempts to send data
    Then the transfer is held or denied as specified by safe fallback
    And no success event is emitted before enforcement is verified
~~~

These scenarios are **acceptance criteria**, not evidence that they have executed against a specific system. Tests must inspect results at the **actual transmission or storage point**, not merely frontend status codes.

## 27. Hands-on exercise: customer support portal and partner sharing

### Context

An enterprise runs a multi-tenant support portal managing:

- **A — Support tickets:** ticket ID, issue type, status, free-text notes, support history.
- **B — Delivery data:** order ID, recipient name, address, contact number, delivery status, purchase history.
- **C — Quality reports:** on-time resolution rate per support team/week; includes very small teams.
- **D — Integration file:** contains a suspected secret string used by a partner system.
- **E — Internal guides:** owner-approved for a specific employee group.

Currently the app exhibits these behaviors:

1. New files default to **anyone-in-organization can view**.
2. Ticket creators can type any external email into Share.
3. The backend checks login only, ignoring whether the ticket is assigned.
4. Exporting B returns the full `CustomerEntity`; partners are assigned only a subset of orders.
5. A file is labeled Internal, yet an old public link still works.
6. The `TICKET_UPDATED` event carries full notes to a multi-consumer topic.
7. When the policy service is unreachable, the API auto-allows “to prevent disruption.”
8. Production snapshots are copied to staging; debug logs store raw payloads.

### Tasks

1. Write a **default deny statement** for each asset type A–E, specifying who receives initial access and what stays closed by default.
2. Separate **view, edit, share, export, and public-link permissions** plus tenant/object access.
3. Design a **policy matrix** (actor × action × label × recipient × purpose × scope) for at least three use cases.
4. For B, define a **field/row allowlist** for delivery partners and explain why purchase history is excluded.
5. For C, determine when aggregated reports need small-group controls and label re-review.
6. For D, describe handling suspected secrets: block invalid shares, escalate to authorized security, and keep values out of tickets/logs.
7. Design a public-link workflow strictly for **approved copies**, with audience, rights, expiry, revocation, and audit.
8. Address files **moved into broad-access folders**, guests added to groups, and cached responses persisting after revocation.
9. Propose denial responses and reason codes that **avoid leaking protected content**.
10. Draw a data map covering APIs, exports, events, logs, search, previews, backups, tests, and recipients.
11. Write at least **eight test cases**: unauthenticated, cross-tenant, no grant, stale label, explicit grant, field over-sharing, fail-closed, async race, restore.
12. Describe incident response when file B is mis-sent: stop further transfer, verify recipients/records, preserve minimal evidence, escalate per workflow, and address downstream copies.

### Reference guidance

**A:** only agents assigned to the ticket read info required to resolve it; tickets never appear across tenants. **B:** delivery partners access only assigned orders and needed delivery fields under purpose/contract. **C:** aggregates may omit direct identifiers, yet small groups or overlapping filters still need review. **D:** suspected live secrets must never be tested arbitrarily on unauthorized external tools; route safely to verify and rotate if needed. **E:** may be shared internally with the defined group via a scoped explicit allow, without requiring manual clicks per read.

Policy should **deny by default across all unverified sharing paths**, while offering a smooth workflow: **request → check purpose/recipient/label/field/row → approve → time-bound grant → transfer via PEP → audit outcome → revoke/retention**. For mis-sent data, revoking a link does not erase downloaded files; assess scope and handling duties under incident response.

## 28. Common anti-patterns

| Mistake | Consequence | Fix |
|---|---|---|
| Enabling public links by default on new files. | Data can leak before classification. | Private/restricted by policy and explicit grants. |
| Treating the `Public` label as permission to publish any file. | Unapproved drafts or unauthorized files get exposed. | Check publication decision, contents, owner, and version. |
| Hiding only the Share button in the UI. | APIs/exports/webhooks still transfer data. | Enforce at backend, storage, and all PEPs. |
| Checking only `employee` role. | Whole company reads data outside task need. | Object/tenant/field/purpose authorization. |
| Relying on parent folder defaults without checking effective ACLs. | Sensitive files inherit broad access. | Check inheritance, moves, and memberships. |
| Assuming long random links cannot leak. | Links get forwarded and logged everywhere. | Enforce audience, expiry, auth, revocation, audits where fit. |
| Missing label = Public. | Unreviewed docs become open. | Interim protection, hold, and classification. |
| Letting a user’s typed reason override any block. | Unapproved, unbounded bypasses. | Authorized exceptions, expiry, explicit hard-denies. |
| Allowing on policy timeout. | Data exits when control visibility is lowest. | Fail-closed appropriately on risky transfers. |
| Checking permissions only when queuing async jobs. | Access/content changes before dispatch. | Snapshots, revalidation, TOCTOU controls. |
| One shared grant for all partners on a domain. | Unbounded recipients, purposes, and fields/rows. | Narrow contracts per recipient and assignment. |
| Sending full entities and asking partners to filter. | Excess data already crossed external boundary. | Source and PEP projections/DTOs. |
| Broadcasting full-record events to shared topics. | Consumers/DLQs hold out-of-purpose data. | Purpose-scoped event schemas, ACLs, retention. |
| Hiding names on dashboards and calling them public. | Small groups reveal individuals. | Assess aggregate impact and granularity. |
| Treating link revocation as deleting all copies. | Downloaded copies persist. | Downstream policy, retention, incident handling. |
| Restoring backups along with old open permissions. | Revoked rights come back alive. | Reconcile labels/ACLs/permissions before serving. |
| Logging raw payloads in audits to prove blocks. | Creates a second sensitive datastore. | Log minimal metadata, decisions, and PEP outcomes. |
| Being rigid with zero legitimate workflows. | Users adopt unmanaged shadow channels. | Safe UX, narrow approvals, reasonable SLAs. |

## 29. Default deny sharing design checklist

1. **Is “sharing” fully defined?** APIs, links, email, exports, events, files, search, previews, endpoints, and copies?
2. **Do new assets start safe?** No public/external sharing by default, including inherited permissions?
3. **Are read, edit, export, and grant rights separated?** Does view avoid implying share or download?
4. **Are actors/recipients verified?** Client-asserted purposes, partners, or approvals never trusted blindly?
5. **Are asset versions and active labels verified?** Unlabeled/stale files held rather than treated as Public?
6. **Does policy evaluate purpose and processing conditions?** Sharing never inferred from an NDA or generic checkbox alone?
7. **Are fields, rows, and granularity minimized?** Never sending full profiles when status or assigned orders suffice?
8. **Are external links and guest access checked?** Audience, expiry, revocation, inherited groups, and legacy links?
9. **Do the backend and PEPs actually enforce?** UI is never the sole barrier?
10. **Are error states handled safely?** Registry timeouts, incomplete scans, and policy mismatches never fail-open?
11. **Are TOCTOU and async/retry paths tested?** Access/recipient changes between approval and dispatch?
12. **Are folder moves and templates checked?** Objects never inherit overly broad ACLs on clone/move?
13. **Do logs, caches, search, and previews share identical limits?** No leaked snippets, keys, or raw bodies?
14. **Are events/CSV/XLSX/PDF exports verified?** Disallowed fields/layers genuinely removed, not merely hidden?
15. **Are exceptions narrow, time-bound, and approved?** Hard prohibitions never overridden?
16. **Are minimal audits and outcomes logged?** Distinguishing policy denial from successful PEP blocking?
17. **Are retention, deletion, and downstream rules covered?** Exports, backups, tests, and restores have owners and schedules?
18. **Are authorized workflows tested?** Legitimate business never blocked unnecessarily by vague rules?
19. **Are effective permissions and stale grants measured?** Not merely checking a `public` boolean on files?
20. **Do label, recipient, or purpose changes trigger review?** Preventing old permissions from drifting wider silently?

**Default deny sharing embeds privacy right at the starting line of design: no out-of-scope sharing privilege arises until conditions are met, and only exact permissions needed for an approved purpose, recipient, asset, and version are opened.** Its value lies not in a “Private” toggle, but in **effective permissions, real blocking at every transfer boundary, field/row minimization, time-bound exceptions, change reviews, and lifecycle handling of copies and recipient data**. Combined with classification, DLP, masking, retention/deletion, and controlled auditing, organizations enable safe collaboration while curbing default over-sharing.
