# Location Change in the Mover Lifecycle: Updating Identity, Access, and Conditions

**Location change** is a **Mover lifecycle** event occurring when an identity's workplace, facility, assigned region, or permitted resource-usage location changes. For example, an employee moves from the Hanoi office to the Ho Chi Minh City office; a contractor rotates to another client site; or staff work temporarily in another country under agreement. This event can alter **identity attributes, system access, regional data scopes, network access, and physical facility entry**, even when the person's job title stays the same.

In **Identity and Access Management (IAM)**, a simple address update does not guarantee permissions are right. The system must know **which location is the authoritative source**, **when the change takes effect**, **which permissions must be added and revoked**, **whether contextual access policies still fit**, and **whether target applications applied the change**.

This lesson belongs to the **Mover lifecycle** chapter of the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** identity lifecycle module. The content connects to the **Joiner–Mover–Leaver (JML)** model, from verifying and creating accounts at onboarding to adjusting permissions upon location transfer and revoking residual access when a location or work relationship is no longer valid. Components such as **IdP, SSO, SCIM, RBAC/ABAC, service accounts, and auditing** work together to ensure actual permissions are accurately updated.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **official work location** from **network or device access location at sign-in time**.
2. Identify common location transfer events, data sources, and effective timing for each.
3. Compute **permissions to add, revoke, and keep** when a user changes facilities, regions, or countries.
4. Design attribute synchronization flows across IAM, IdP, SSO, SCIM/APIs and verify permissions in applications.
5. Evaluate impacts on **RBAC, ABAC, conditional access, VPN/ZTNA, physical entry rights, regional data**, and active sessions.
6. Detect state drift, lingering old-location permissions, and audit or privacy risks.
7. Propose workflows for permanent transfers, temporary assignments, or remote work.

## 2. "Location" in IAM Encompasses Multiple Concepts

Using a single `location` field for every purpose easily leads to bad decisions. Separate these types of information:

| Concept | Example | Common Data Source | Can Impact |
|---|---|---|---|
| **Official work location** | Hanoi Office | HR or contractor management system | Facility rights, internal groups, workplace-based policies |
| **Assigned site/office** (*site assignment*) | Site `HCM-02` | HR, facilities, authorized sponsor | Badges, internal network, printers, labs |
| **Business region** | South | Sales assignment system or data owner | Customer record scopes, reports, tenants |
| **Authorized work country** | Vietnam | HR/contract and relevant authoritative sources | Cross-border access rules, data controls |
| **Temporary work location** (*temporary assignment*) | 5-day trip to Singapore | Business travel request/official approval | Time-bound exceptions, access conditions |
| **Current session location** | IP address inferred in a region | Network/device signals at login | Anomaly detection, conditional access |
| **Contact/residential address** | Mailing address | Personal profile verified per policy | Correspondence, not default access grants |

**Key principle:** Location inferred from IP, GPS, or Wi-Fi access points **does not equal** official work location. IPs can be affected by VPNs, proxies, corporate networks, mobile devices, or inaccurate geolocation databases. Session location signals are useful for risk assessment, yet never autonomously alter HR attributes or grant access to another region's data.

Example: An is officially transferred from Hanoi to Ho Chi Minh City, yet logs in during a business trip in Da Nang. `assignedSite=HCM-02` can remain valid for business permissions; meanwhile, current network location serves as a signal to assess session risk.

### Location Is an Attribute, Not a New Identity

A standard office move **does not create a new user**. Stable identity, audit history, accounts, and authentication methods can continue to be used per policy. The system updates attributes and related permissions while preserving traceability of **the same subject before and after the change**.

Avoid creating two identities for the same person just because an office code or username changes. If legacy systems bind accounts to sites, assess how to **migrate or link accounts safely** to avoid orphaned accounts.

## 3. Mover Events with a Location Element

| Event | Nature of Change | IAM Consequences to Consider |
|---|---|---|
| **Permanent office transfer** | Official workplace changes | Revoke old facility rights, grant new facility rights |
| **Business territory change** | Data/business region changes even in the same office | Update ABAC scope, reporting groups, customer access |
| **Short-term business travel** | Present at another location for an approved period | Temporary guest/facility access, TTL, and session conditions |
| **Remote/hybrid work** | Workplace policy changes or user rotates locations | Check device, network, and access rights per policy |
| **Cross-country transfer** | Work country and data governance context change | Review cross-border policies, data scope, and licensing |
| **Contractor site change** | Project site or client scope changes | Check sponsor, approved sites, expiration date |
| **Site closure/re-coding** | Organizational structure change, not necessarily personnel change | Migrate site mappings and dependent rights without omissions |
| **Facility entry suspension** | Physical rights restricted by a separate event | Handle badges and related systems; do not infer digital permissions without policy |

Each event should clearly state **old location, new location, change type, effective date, duration if temporary, and approval source**. For business travel, temporary access may coexist with primary workplace rights for the permitted window; permanent transfers generally require reviewing and revoking old-location permissions.

## 4. Authoritative Sources and Data Quality

Location-driven Movers typically originate from **HR**, a Vendor Management System (VMS), facilities management, project assignment systems, or designated business sources. The organization must define which system has **authority to update each attribute**, rather than picking whichever record arrives last.

| Attribute | Example | Verification Questions |
|---|---|---|
| `personId` | `P-2048` | Is this the stable identifier of the same individual? |
| `previousSiteId` | `HN-01` | Was the prior state reliably recorded? |
| `newSiteId` | `HCM-02` | Does the site exist, is it active, and is it permitted? |
| `businessRegion` | `south` | Does the business region change with the site or is it independent? |
| `effectiveAt` | Change timestamp with clear timezone | When must new and old permissions be processed? |
| `temporaryUntil` | Trip expiration date | Will temporary permissions auto-revoke? |
| `approvalReference` | Transfer decision ID | Who approved and with what scope? |
| `eventVersion` | Event version or sequence number | Is there risk of stale events overwriting newer data? |
| `sponsorId` | Project lead | Is re-approval needed for a contractor? |

Example of a normalized business event, **not a mandatory standard schema**:

~~~json
{
  "eventType": "WORK_LOCATION_CHANGED",
  "eventId": "EVT-3021",
  "personId": "P-2048",
  "oldSiteId": "HN-01",
  "newSiteId": "HCM-02",
  "effectiveAt": "2026-12-01T00:00:00+07:00",
  "permanent": true,
  "approvedBy": "M-117",
  "eventVersion": 8
}
~~~

Time formats must be consistent across timezones and approved business milestones. Keep **canonical site identifiers** separate from display names like "HCM", "TP.HCM", or "Ho Chi Minh City"; otherwise, free-text string matching easily causes errors.

**Data quality dictates access quality.** If a new site is not yet mapped in the location catalog or data conflicts, IAM should hold the request for handling rather than defaulting to a broadly privileged site.

## 5. End-to-End Location Change Workflow

A practical model comprises:

~~~mermaid
flowchart TD
    A["Authoritative source<br/>HR / VMS / site owner"] --> B["Receive location event<br/>ID, old/new site, timing"]
    B --> C{"Valid, right subject,<br/>and right version?"}
    C -->|No| X["Stop / handle discrepancy<br/>do not auto-grant access"]
    C -->|Yes| D["Compute desired state and access<br/>RBAC / ABAC / exceptions"]
    D --> E["Determine permissions to add,<br/>revoke, keep"]
    E --> F["Apply changes to IdP,<br/>groups, apps, network, and badge"]
    F --> G["Read back each system<br/>effective access and state"]
    G --> H{"Matches desired state<br/>and effective timing?"}
    H -->|Yes| I["Store evidence and notify<br/>Mover complete"]
    H -->|No| J["Report error, track, reconcile<br/>per policy"]
    J --> F
    I --> K["Periodic review / Leaver<br/>revoke residual access"]
~~~

### Step 1 — Receive and Verify Event

Verify that the relocating person has a valid status, event details are not stale, the new site exists in the recognized catalog, and the effective date is confirmed. For contractors, check that **engagement, sponsor, and permitted sites** remain active.

Do not let a late older event overwrite a more recently updated site. Use source versions, trusted timestamps, current state, and reconciliation mechanisms.

### Step 2 — Determine Access Impact

Distinguish permissions tied to **role**, **site**, **data region**, **access conditions**, and **temporary exceptions**. A location change does not necessarily alter the entire role, yet may change attribute-derived permissions.

For instance, an accountant retains the `finance_analyst` role, yet viewing vouchers for facility `HN-01` must switch to corresponding permissions for `HCM-02` if organizational policy scopes data by site.

### Step 3 — Plan Additions and Revocations

Avoid the **"only add the new site group"** model. A Mover plan must also calculate permissions to remove from the old site.

If the system must support uninterrupted work transition, grants/revocations can be staged per **effective milestones and approved windows**, while never extending sensitive access outside policy. Dependent operations need owners and failure-handling paths.

### Step 4 — Execute Across Relevant Systems

Depending on systems, this may include:

- Updating site/region attributes in IAM and the IdP.
- Adjusting groups or roles controlling application permissions.
- Syncing attributes and users/groups via SCIM or suitable APIs.
- Adjusting business data scopes, partitions, or tenants.
- Updating VPN, ZTNA, device policies, and network access per approved work location.
- Provisioning entry to the new facility and revoking old badge/facility access.
- Reviewing direct file shares, repository permissions, cloud environments, operational systems, or site-specific tools.

### Step 5 — Reconcile and Notify

Declare completion only when mandatory targets are verified. If the IdP has updated yet applications have not altered permissions, the aggregate status remains **syncing or partial failure**.

Users need guidance on which apps/connections to use at the new workplace and when new rights take effect. Helpdesk needs per-target status visibility, not just a "location transferred" label.

## 6. Recalculating Access: Add, Keep, and Revoke

Suppose before transferring, an employee holds:

~~~text
Current:
  base.email.use
  finance.invoice.read@HN-01
  building.entry@HN-01
  network.internal@HN-01

Desired after transfer:
  base.email.use
  finance.invoice.read@HCM-02
  building.entry@HCM-02
  network.internal@HCM-02

To add:
  finance.invoice.read@HCM-02
  building.entry@HCM-02
  network.internal@HCM-02

To revoke:
  finance.invoice.read@HN-01
  building.entry@HN-01
  network.internal@HN-01

To keep:
  base.email.use
~~~

Conceptually:

~~~text
add    = desired - effective
revoke = effective - desired
keep   = desired ∩ effective
~~~

However, **effective access** can stem from multiple sources: RBAC groups, ABAC conditions, direct grants, nested groups, resource sharing, or time-bound exceptions. Do not delete a valid permission sponsored by **another active engagement**. Ideally track **grant provenance** to distinguish old-site permissions needing revocation from independent rights still valid.

### 6.1. Site-Based RBAC

Organizations may use `site_hn_staff` and `site_hcm_staff` roles. Mover must swap roles per authoritative source decisions. RBAC is easy to understand, yet can spawn too many roles if site × department × project × environment combinations grow too large.

### 6.2. Attribute-Based ABAC

ABAC can use `assignedSite`, `businessRegion`, `engagementStatus`, resource attributes, and context to constrain permissions. This helps when job roles stay constant while data scopes shift by location.

**Pseudocode** example, not a complete production policy:

~~~python
def can_view_site_document(user, document, session, now):
    if user.engagement_status != "active":
        return False
    if not session.is_valid or not session.meets_assurance_policy:
        return False
    if "finance_analyst" not in user.roles:
        return False
    if user.assigned_site_id is None:
        return False
    if user.assignment_effective_at > now:
        return False
    if document.site_id != user.assigned_site_id:
        return False
    if not document.is_approved_for_finance_role:
        return False
    return True
~~~

If the user switched to `HCM-02`, requests to read `HN-01` vouchers no longer meet the site condition unless another valid policy permits it. ABAC must be **enforced at APIs and data queries**, not merely by hiding UI buttons.

### 6.3. Do Not Mechanically Infer Site from Role

Someone holding `regional_manager` may need multiple sites; a technical contractor might only enter server rooms of a sponsored site. Permissions must adhere to **actual duty scope**, data policies, and approvals rather than mapping "one person = one site" if business operations allow multiple sites.

## 7. IdP, SSO, SCIM, and Application Entitlements

The **IdP** commonly stores groups or attributes supporting sign-in, while **SSO** federates authentication to applications. **SCIM** supports user/group sync where targets implement compatible endpoints. Yet a site change does not automatically update every permission just because an IdP field changed.

| Layer | Example Change | Evidence to Check |
|---|---|---|
| **HR/VMS** | `assignedSite=HCM-02` effective from new date | Source, decision, and timing |
| **IAM policy** | HN rights dropped, HCM computed per policy | Desired permission set and rationale |
| **IdP** | Site groups or related attributes changed | Current account/groups/claims |
| **SCIM/API** | Attributes or groups synced to app | Target account readback result |
| **Application** | Site data permissions and actions updated | Actual authorization check |
| **SSO/session** | Issued tokens/claims may still contain prior site | Session refresh policy, token TTL, revocation when needed |
| **VPN/ZTNA/badge** | Network and facility rights change | Actual state in access devices/systems |

A SCIM User may carry address fields per schema, yet **contact address is not necessarily the authoritative site attribute for authorization**. Custom fields such as `assignedSiteId` require schema extensions, mappings, or platform-specific APIs. Never assume an application's sync capability solely from it "having SCIM."

In particular, an **already-issued SSO token** may reflect attributes prior to the transfer. Determine when applications re-check permissions/attributes, token lifetimes, session update mechanisms, and risk levels. When sensitive access is revoked, you cannot merely wait for the user to log in again if policy demands terminating access sooner.

## 8. Conditional Access and Sign-In Location Signals

**Conditional access** enforces access conditions based on context such as authentication assurance, device, network, session risk, and sometimes connection region. An **official location change** may require updating location-based access rules, yet must not be confused with **IP location change detection**.

Examples:

- An employee moved offices from Hanoi to HCMC: new facility rights are granted per HR source; signing in via a Hanoi IP during a business trip is not enough to conclude HR data is wrong.
- A session appears from an unfamiliar network: the IdP may require step-up authentication or block per policy, even when work site did not change.
- An "impossible travel" signal is a **risk indicator needing evaluation**; VPNs, proxies, inaccurate IP geolocation, or network routing can trigger false alerts.

| Signal | Appropriate Role | Should Not Be Used To |
|---|---|---|
| Approved HR site | Official business attribute | Guess exact current physical coordinates |
| Confirmed work country | Evaluate data policies and scoped access | Replace in-app authorization checks |
| Session IP/geolocation | Conditional access signal and anomaly detection | Autonomously alter HR department/site |
| Managed device | Access protection condition | Prove contractual work location |
| MFA/step-up result | Elevate session trust per policy | Auto-grant access to another site's data |

Organizations must balance defense capabilities with **privacy and location signal accuracy**. Do not collect continuous GPS coordinates solely because site-based authorization is required if approved assignment data achieves the objective.

## 9. Physical Access, Network, and Site-Scoped Resources

Location changes can simultaneously impact digital and physical access:

| Resource | May Need Adding | May Need Revoking |
|---|---|---|
| **Access badges/door locks** | Doors, floors, labs at new facility | Doors and restricted zones at old facility |
| **Corporate network/VPN/ZTNA** | Connection policies to new services matching role | Old network/VPN groups used only for prior site |
| **Servers and ops systems** | Systems managed at the new site | Old SSH, console, jump host access |
| **Business applications** | New region data or workflows | Old region customers, vouchers, tickets |
| **Document shares/code repos** | New project spaces/groups | No longer valid prior-site document access |
| **Devices and peripherals** | Printers, meeting apps, lab gear as needed | Devices bound solely to the old site |

**Badges and digital accounts are often managed by different systems.** A Mover might be updated in the IdP while the old facility's entry badge still works. Identify **each system's owner**, event intake method, and readback conditions.

Conversely, it is not always necessary to revoke every network permission upon changing offices; some permissions are global organizational rights. Change only what policy and business justification tie to the site.

## 10. Permanent, Temporary, and Multi-Site Transfers

### 10.1. Permanent Transfer

**Scenario:** Employee An moves from `HN-01` office to `HCM-02` on 01/12.

Desired workflow:

1. HR confirms transfer and effective milestone.
2. IAM computes new site groups/permissions and revokes groups/permissions valid only at the old site.
3. Updates site attributes, app lists, VPN, and badges per system.
4. Confirms HCMC data access works accurately and HN access has ceased if no basis remains.
5. Notifies how to access the new facility and status of systems requiring user reactivation.

Pre-provisioning certain resources for day-one readiness must be controlled by **effective timing**; do not default to long multi-day permission overlaps.

### 10.2. Short-Term Business Travel

**Scenario:** An works three days at the Hanoi office before returning to HCMC.

Here the **official work site may stay unchanged**. The organization can grant visitor badge rights or meeting room access in HN with a short duration, instead of reassigning all site-based business permissions and reversing them afterward.

Temporary attributes should carry **approver, scope, start time, end time, and revocation verification**. When a trip ends early, provide a mechanism for early revocation.

### 10.3. Multi-Site Work

Personnel supporting multiple locations may hold `allowedSites={HN-01,HCM-02}` per verified need. Holding multiple valid sites must reflect a **justified business rule**, not accumulated groups across repeated relocations.

Check effective permissions at each site to avoid accidentally allowing organization-wide data reads merely because someone enters multiple buildings.

### 10.4. Cross-Country Transfers or Cross-Border Access

Country changes can touch **contractual rules, data access rights, data storage/processing policies, information classification, and customer commitments**. No single legal rule applies uniformly to every organization and dataset. IAM should receive policies from authorized bodies and **enforce confirmed access conditions**, rather than inferring "new country always allowed/denied" from a country name.

If data access at the new site needs additional approval, surface the status clearly and never auto-grant out-of-policy permissions just to avoid disruption.

## 11. Handling Service Accounts and Machine Identities

**Service accounts** do not have a work office like employees, yet **workload deployment locations** or resource sites can change. For instance, a monitoring agent moves from the HN facility to HCMC, or a service runs in a different cloud region.

In such cases, verify:

- Are **workload ownership** and service purpose still valid?
- Is access to old endpoints, networks, buckets, or cloud resources still needed?
- Are credentials, tokens, and workload identities bound to the wrong environment or site?
- Do connection policies, firewalls, DNS, endpoints, or regional data permissions need updates?
- Can logs and audit evidence trace back to the workload/owner rather than just a generic account name?

Do not alter a human's HR attributes to represent server locations. For service accounts, the **authoritative source** is usually a service management system, infrastructure registry, or technical owner; machine-to-machine permission lifecycles operate independently yet can link to Mover/Leaver events of individuals who previously held credentials.

## 12. Common Errors in Location Change Handling

| Symptom | Possible Cause | Remediation |
|---|---|---|
| User moved offices yet still enters old lab | Badge was not revoked | Sync access control system, read back door rights |
| Can view data from both old and new regions | Only added groups/roles without recalculating access | Recalculate desired access and reconcile grant provenance |
| An app still displays old site | SCIM/API out of sync or app caching data | Check mapping, integration errors, and refresh mechanism |
| SSO login works but business action denied | Claims or app account not updated | Identify distinction across authentication/provisioning/authorization |
| Traveling employee had HR site changed wrongly | Used IP or GPS as official source | Distinguish assignment attributes from session location |
| Trip ended yet temporary door rights remain | Missing expiry or revocation workflow | TTL, owner, and post-expiration verification |
| Site transfer created a second account | Site code embedded in identity key without control | Use stable identity and account mapping |
| Old event overwrote new site | Missing version/late-event checks | Inspect current state and ordering |
| Country changed yet data rights stayed unchanged without policy check | Missing resource-level impact review | Data owners/policy decide; IAM enforces |
| Permission revoked from group yet old session works | App holds stale claims/tokens | Identify token/session mechanisms and revocation limits |

**Do not conclude "done" solely from HR or IdP state.** A site change finishes only when in-scope systems requiring updates have received and enforced the right new permissions.

## 13. Auditing and Reconciliation in Location Mover

Audit records should suffice to answer:

1. **Who** relocated, and which identity and accounts were affected?
2. **Who confirmed** and **which source** had authority for the new location?
3. **When** did the event take effect, and in which timezone?
4. **Which permissions were added, revoked, or kept**, based on which policies or approvals?
5. **Which systems** processed it and returned what results?
6. **Are there partial errors, exceptions, stale tokens, or direct grants** requiring follow-up?
7. **Were final states** across each application, network, and physical badge read back?

Link the audit trail across **Mover event ID → identity → grant/revoke decisions → target account → readback**. Avoid logging tokens, passwords, identity documents, or unnecessary sensitive location data.

Some operational metrics:

| Metric | Meaning |
|---|---|
| **Mover completion rate** | Percentage of site changes deployed and verified across mandatory systems |
| **Time to correct access** | From effective milestone until new-site permissions work and revocable old access ends |
| **Residual location access** | Old-site permissions lacking basis yet remaining active |
| **Failed target updates** | Number of apps/VPNs/badges with errors or out of sync |
| **Temporary access overdue** | Temporary site permissions past expiry without confirmed revocation |
| **Unexpected location policy denials** | Denials caused by bad mapping or missing data needing root-cause analysis |
| **Orphan site assignments** | Groups/sites lacking owners or unmapped to the location catalog |

Thresholds/SLAs depend on sensitivity, business need, technical capability, and policy; do not impose a single number universally across all enterprises.

## 14. Practice Scenario: Transferring from Hanoi to Ho Chi Minh City

**Context:** Mai works in Customer Support. Effective 15/12, Mai officially transfers from `HN-01` to `HCM-02`, keeping the `support_agent` role while taking over Southern region customers. Mai currently has access to the Northern ticket system, a support room in the HN office, and that facility's dedicated VPN group.

### Improper Handling

- Only editing `office=HCM` in the user's profile.
- Keeping all Northern ticket roles and the HN badge.
- Adding HCM groups so Mai can start working.
- Skipping application authorization checks; looking only at the IdP and declaring completion.
- When the user reports still seeing Northern customers, blaming "cached data" without investigating effective access.

The consequence is that Mai accumulates **data and physical permissions no longer under her responsibility**.

### Controlled Handling

1. **Source:** HR emits an event with Mai's identifier, old/new site, and effective milestone. The customer assignment system confirms the new region.
2. **Analysis:** IAM retains `support_agent`, computes ticket permissions `region=south`, site permissions `HCM-02`; marks North/HN permissions unjustified.
3. **Execution:** Update groups/attributes at the IdP, sync the ticket app via supported mechanisms; update VPN and badge policies.
4. **Verification:** Read back ticket permissions, verify Southern region data is accessible while Northern data is denied unless validly justified; confirm old door access is revoked.
5. **Notification:** Inform Mai when HCM resources become usable, how to access apps, and support channels for errors.
6. **Tracking:** If any target has not updated, log partial error status, owner, and remediation plan; do not report Mover complete.
7. **Post-check:** Review direct shares or exception rights tied to HN, plus sessions/tokens that might retain stale details.

If Mai has an approved task to keep supporting a few Northern tickets, issue a **separate scoped and time-bound grant** rather than preserving all Northern rights from the old role.

## 15. Self-Check Exercises

### Scenario A — IP Moves, Workplace Does Not

An employee still works at the Hanoi office yet connects over a VPN showing a Singapore IP.

**Question:** Should `assignedSite` be updated to Singapore and that site's permissions granted?

**Hint:** No. IP is a session context signal; official location must come from an authoritative source. Login risk can be evaluated per policy without altering business permissions.

### Scenario B — Site Transfer and Residual Data Access

An analyst transfers from site A to site B, yet both data groups remain in the IdP.

**Question:** Why is seeing group B appear insufficient to declare success?

**Hint:** Mover must inspect effective permissions across both groups and other grant sources, revoke unjustified site A permissions, and verify inside actual applications.

### Scenario C — One-Week Business Trip

An engineer visits another site for seven days to maintain equipment. Management wants to grant badge access to the equipment room for that week.

**Question:** Should official workplace and all data permissions switch to the new site?

**Hint:** Usually treat this as **temporary time-bound access** tied to the assignment rather than a permanent Mover. Require approval, scope, TTL, and revocation verification.

### Scenario D — SCIM Reports Success but App Shows Old Data

After a transfer, IAM updated the site field in the IdP and sent a sync request. The application still lets the employee view reports from the prior site.

**Question:** What must be checked next?

**Hint:** Check attribute-to-app mapping, effective roles/permissions, API-enforced policies, caches, tokens/sessions, direct grants, and readback results. Sending a command successfully does not replace authorization verification.

### Scenario E — Two Parallel Engagements

A contractor finishes an assignment at site A while continuing to support site B under another active contract.

**Question:** Can the entire identity be disabled or all permissions deleted?

**Hint:** Determine which permissions rely on engagement A and which remain valid under B, then revoke the unjustified portion. Separating identity from engagement prevents wrongful revocation.

## 16. Location Change Workflow Checklist

- [ ] **Source:** Verified the Mover event from HR/VMS or authoritative source, not inferred from IP/GPS?
- [ ] **Identity:** Stable identity and accurate account mapping, no duplicates created on site change?
- [ ] **Semantics:** Distinguished workplace, business region, temporary travel, and session location?
- [ ] **Timing:** Proper effective milestone, timezone, expiration, and event version?
- [ ] **Scope:** Identified old/new sites, projects, data regions, owners, and valid exceptions?
- [ ] **Access:** Calculated permissions to **add, keep, and revoke**, including direct and inherited rights?
- [ ] **Policy:** Do RBAC/ABAC/SoD and access conditions still align with the new role/duties?
- [ ] **Sync:** Do related IdP, SCIM/APIs, apps, VPN/ZTNA, and badges have owners and tracked states?
- [ ] **Sessions:** Evaluated token validity, attribute caches, and revocation of sensitive access when needed?
- [ ] **Data protection:** No inferred cross-border grants, no excessive location collection?
- [ ] **Readback:** Verified actual permissions at each target and distinguished partial failures?
- [ ] **Audit:** Recorded source, approval, event ID, permission changes, and verification outcomes?
- [ ] **Lifecycle:** Established periodic review of old-location permissions and future Leaver handling?
- [ ] **Machine identities:** If workload/deployment site changed, reviewed service account owners and permissions separately?

**Remember:** **Location change** is a **Mover lifecycle** event impacting multiple IAM layers. To manage it properly, update location attributes from a **trusted source**, recalculate **permissions by role and context**, execute **new grants and old revocations** across IdP, SSO, SCIM, applications, network, and physical systems, and **reconcile actual state**. Reading back and resolving leftover permissions is precisely what reduces **residual access** throughout the Joiner–Mover–Leaver lifecycle.
