# Access revoke: Revoking data access permissions by purpose, label, and lifecycle

> **Chapter:** Access control  
> **Topic:** Access revoke  
> **Learning scope:** Within the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, access revocation must operate alongside data inventory, sensitivity classification, collection and sharing limits, masking, retention, deletion, and protecting copies in logs, backups, file exports, and test environments.

## Learning objectives

After this lesson, learners can:

1. Explain **access revoke** and distinguish **revoking grants, roles, business relationships, sessions, tokens, API keys, and file download rights** from **deleting data, stopping processing for a purpose, or retention expiration**.
2. Determine **whose permissions are revoked, for which actions, on which assets, effective from when, and across which access paths**, avoiding a single generic `disabled` flag for every situation.
3. Combine **RBAC, ABAC, ReBAC**, data classification, and purpose/recipient checks to resolve effective permissions, including task-, tenant-, and time-scoped rights.
4. Design **PDP/PEP**, authoritative grant sources, versioning, cache invalidation, and reauthorization mechanisms to block reuse of stale permissions.
5. Analyze limitations of **self-contained JWTs, refresh tokens, session cookies, API keys, signed URLs, and OAuth tokens**, as well as revocation feasibility for already-issued files/download links.
6. Execute consistent revocations across **APIs, databases, queues, async jobs, events, streams, search, object storage, BI, external providers, and offline devices**.
7. Design **minimal auditing, incident response, controlled emergency access, revocation SLAs, and per-path verification**.
8. Apply illustrative policy-as-code pseudocode, SQL, Java/Spring Security snippets, test suites, and hands-on scenarios in sensitive-data systems.

## 1. What is access revoke?

**Access revoke** is the action of **terminating or narrowing a subject’s ability to perform an operation on a resource** when permissions, conditions, or purposes are no longer valid. Subjects can be **users, groups, service accounts, applications, providers, or data recipients**. Resources can be **records, fields, APIs, files, folders, storage objects, reports, datasets, documents, access keys, or workflows**.

Examples:

- A customer support agent is unassigned from a case: revoke read permissions on the case record and associated fields.
- A delivery partner completes a trip: stop lookups of raw delivery addresses and contact numbers for that trip.
- An employee leaves the company: disable corresponding sessions and active business permissions per workflow.
- An API key leaks: invalidate the key and block issuing new sessions or requests based on the old key.
- An exported file meant only for an approved group: revoke download rights via the app or controlled distribution path.
- A **break-glass** permission expires: return to normal scope and review actions taken.

**Revocation must be understood at enforcement points**, not merely editing a row in a `user_role` table. If stale permissions remain cached, tokens stay accepted, workers stay running, or objects remain public, actual behavior may fall short of expectations.

### 1.1. From configured permissions to effective permissions

An actor can obtain rights from multiple sources:

~~~text
Direct grant
  + Role membership
  + Group/team membership
  + Active case assignment
  + Tenant relationship
  + Delegated permission
  + Temporary elevated access
  + Service-to-service credential
  + Document/file sharing grant
  + Conditions: purpose, label, time, device, workflow state
       -> Effective permissions at enforcement points
~~~

**Revoking one permission source** does not always end effective permissions. If a user loses a direct grant yet remains in a group with equivalent rights, an access path may stay open. Evaluate **all entitlement paths**, not just one table.

## 2. How revocation differs from deletion, correction, retention, and purpose withdrawal

| Activity | Primary effect | What it does not resolve alone |
| --- | --- | --- |
| **Revoke permission** | Blocks new operations by an actor/scope | Source data and copies can still exist |
| **Disable account** | Prevents identity from logging in or acting depending on system | Tokens, keys, sessions, other apps may remain |
| **Terminate session** | Ends one or more sessions | Downloaded files and other credentials unaffected |
| **Revoke token** | Stops accepting token per implementation | Offline resource servers may not re-check |
| **Revoke file share** | Blocks new access via managed sharing channel | Previously downloaded/copied files do not vanish |
| **Restrict processing** | Limits using data for specific purposes or actions | Data may still require retention |
| **Rectify inaccurate data** | Fixes wrong values, preserving accuracy | Actor’s access permissions do not automatically change |
| **Delete data** | Removes data types from defined scope/stores | Does not automatically invalidate all credentials/rights |
| **Retention expiry** | Reaches scheduled disposition milestone | Must evaluate exceptions and copies |
| **Preservation hold** | Retains exact data under preservation duty | Does not grant permission to use/share the data |

**A document retained due to verified obligations can still have operational staff read permissions revoked.** Conversely, deleting data from one store does not prevent an actor from using an active credential to access other data.

### 2.1. Permissions cannot retract already-known data

Revocation **cannot make someone who already saw information forget it**, nor retract screenshots, clipboard copies, or downloaded CSVs. Separate two outcomes:

- **Control of future access:** preventing new accesses or releases across controlled system points.
- **Control of existing copies:** handling via retention, contracts, device management, recipient notifications, and practical deletion/update of copies.

Never claim “revocation succeeded, meaning all copies are deleted.”

## 3. Defining exact revocation targets and scope

A bare `revoke(userId)` command is usually too vague. Specify:

| Dimension | Question to answer | Example |
| --- | --- | --- |
| Actor | Who is affected? | `userRef`, `serviceRef`, `partnerRef` |
| Action | Which operations are revoked? | `read_raw`, `export`, `download`, `share_external` |
| Resource | Which asset/record? | Case A, file version 3, tenant X |
| Field/precision | All fields or raw data only? | Block raw phone, keep status readable |
| Purpose | Which purpose ended? | `active_delivery` |
| Relationship | Which assignment/delegation ended? | `courier–shipment` |
| Validity | Effective from when? | Timestamp case closed |
| Grant path | Via role, group, or another grant? | Support group, direct document share |
| Credentials | Which sessions/tokens/keys remain usable? | Access tokens, download URLs |
| Propagation | Which PEPs/consumers must apply it? | APIs, workers, object stores |
| Risk | What data and harm level? | Restricted label, identity files |
| Evidence | What is verified and what limits remain? | `decisionRef`, status per target |

### 3.1. Revoking one action need not revoke the entire profile

An employee may lose `read_raw_phone` while retaining `read_order_status` for other cases. Deleting the whole account when only one assignment should end disrupts valid work; conversely, revoking a single field while overlooking `export_all` leaves the risk open.

### 3.2. Scope must come from trusted sources

Never trust client-supplied inputs like `tenantId`, `role=ADMIN`, `revokeApproved=true`, or `owner=true`. The server must verify:

- The initiating actor holds revocation authority.
- The target genuinely belongs to the manageable tenant/resource.
- Which sources currently grant the permission.
- Whether the command accidentally removes another person’s or case’s grant.
- Whether preservation holds or emergency situations require special handling.

## 4. Why access revocation belongs to data minimization

**Data minimization** limits not only which fields are collected, but also **how many people, for how long, and for what purposes data remains accessible**. A sensitive field may validly reside in the source store without every role needing to read it throughout its lifecycle.

Example:

1. During delivery, the assigned courier needs the appropriate delivery location.
2. Once delivered, the courier’s permission to view the raw address ends.
3. Delivery records may be retained separately if valid retention grounds exist.
4. Analytics needs only regional counts, never retaining raw contact reads.
5. If a case reopens, a **new case-scoped permission** must be issued rather than reviving all old rights automatically.

**Timely revocation** reduces total opportunities for out-of-need data use even while storage retains necessary records.

### 4.1. Data classification adjusts control strength

| Data/flow group | Example revocation controls |
| --- | --- |
| Truly assessed Public data | Primarily asset/functional controls subject to other limits |
| Internal | Revoke roles/groups upon duty change |
| Confidential contact | Revoke by assignment, purpose, recipient, and time |
| Restricted identity/health documents | Revoke raw rights, sessions, download paths, and viewers; verify deeply |
| Credentials/secrets | Disable/rotate and block usage across all related paths |
| Unstructured files | Revoke object/share/download; protect raw data and metadata |
| Unclassified data | Never default to Public or broad access |

Taxonomies and concrete policies are set by the organization; **classification does not replace need-to-know, purpose, and relationships**.

## 5. Permission models: RBAC, ABAC, and ReBAC

### 5.1. RBAC — Role-based access control

RBAC binds permissions to roles. When an employee leaves a team, the corresponding role can be revoked. Yet the actor may hold the same permission via another role, parent group, or direct grant.

**Common mistake:** removing membership in the UI while the app keeps an unexpired role cache or resource servers skip re-checking effective permissions.

### 5.2. ABAC — Attribute-based access control

ABAC evaluates actor, resource, environment, and activity attributes: **tenant, label, purpose, `workflow_state`, time, `trusted_device`**.

Reference rule example:

~~~text
ALLOW read_sensitive_contact
IF actor.authenticated
AND actor.active
AND actor.tenant == resource.tenant
AND actor.purpose == active_delivery
AND resource.shipment_state == IN_PROGRESS
AND actor.assigned_shipment == resource.shipment_ref
AND label/field policy permits raw access
~~~

When the shipment transitions to `COMPLETED`, the condition fails and new accesses are denied, even if the Courier role itself did not change.

### 5.3. ReBAC — Relationship-based access control

ReBAC models edges like **user `assigned_to` case**, **partner `handles` shipment**, **delegate `can_read` document**. Revoking one relationship edge narrows scope much more accurately than revoking an entire role.

### 5.4. Combining all three

| Condition source | Question answered | What may need revocation |
| --- | --- | --- |
| RBAC | Which action types may the role perform? | Role/group membership |
| ABAC | Do current context and conditions still hold? | Validity, purpose, state, policy attributes |
| ReBAC | Does the actor still relate to the current record/case? | Assignments, delegations, share edges |
| Field policy | Which field types/precisions are readable? | `raw_sensitive_access` |
| Consent/processing policy | Is this processing purpose still permitted under applicable conditions? | Purpose-specific entitlements |
| Session/token policy | Is the authenticated identity still valid? | Sessions, refresh tokens, API keys |

A reliable design computes **effective access** after evaluating all active conditions, never treating a broad role as eternal permission.

## 6. Which events typically trigger revocation?

- Employee leaves, is suspended, or transfers departments.
- User removed from an authorized group.
- Case, shipment, ticket, or project concludes.
- Document shared with the wrong recipient.
- Time-bound grant expires.
- Credential leaks or shows anomalous usage.
- Tenant/subject relationship corrected after misattribution.
- Data label upgraded or policy changes.
- Provider switch or partner relationship ends.
- Individual updates data-processing preferences within valid scope.
- Application found no longer needing raw fields because projections/aggregates suffice.
- Break-glass rights closed post-emergency.
- Download/export rights revoked once recipient retrieved the needed copy.
- System detects a session or device is no longer trusted.

### 6.1. Triggers are not always final conclusions

For example, `case status = CLOSED` may undergo authorized re-reviews, yet should not reopen raw access from an old session by default. Require a **new scoped workflow and grant** if the purpose resumes.

For changes in individual preferences, technical actions depend on the verified processing purpose and lawful basis; **never assume every operation relies on the same consent mechanism**. Never delete all records or halt critical functions from a single boolean flag.

## 7. Lifecycle of an access permission

A grant can have states:

~~~text
REQUESTED -> UNDER_REVIEW -> APPROVED -> ACTIVE
                                         |
                                         +-> EXPIRED
                                         +-> REVOKE_REQUESTED
                                               -> REVOKING
                                               -> REVOKED
                                               -> VERIFIED
REQUESTED -> DENIED
ACTIVE -> SUSPENDED -> REVIEW / REVOKED / ACTIVE_BY_NEW_APPROVAL
~~~

**`REVOKED` in the source of truth** differs from **`VERIFIED` at all enforcement points**. Some PEPs may not yet have received notifications, sessions may linger, self-contained tokens may remain within lifetime, or jobs may have already generated files.

### 7.1. Four distinct timestamps to record

| Timestamp | Meaning |
| --- | --- |
| `requested_at` | Revocation requested |
| `decided_at` | Authorized person/workflow confirmed |
| `effective_at` | Permission considered invalid at policy source |
| `verified_at` per target | Evidence the PEP/consumer blocked access at that specific scope |

Never use `requested_at` as proof all systems stopped serving. Likewise, API `verified_at` does not prove a partner handled already-downloaded files.

### 7.2. Distinguishing soft revoke, hard revoke, and scope reduction

- **Suspend:** pause permission temporarily pending review; never auto-reopen.
- **Revoke grant:** purposefully terminate a permission.
- **Expire grant:** end upon an approved time or workflow trigger.
- **Reduce scope:** retain permission for a subset of actions or records.
- **Disable credential:** invalidate the token/key carrier without necessarily deleting underlying grants.
- **Purge data:** separate data-deletion action; does not replace revocation.

## 8. PDP/PEP: deciding at the point where access actually occurs

Architectures commonly separate:

- **PAP:** manages policies, versions, and approvals.
- **PDP:** renders ALLOW/DENY/REVIEW decisions and obligations.
- **PIP:** supplies attributes on actors, roles, relationships, labels, states, purposes, and revocation versions.
- **PEP:** enforces at APIs, workers, DB adapters, download services, and BI/query gateways.
- **Audit/reconciliation:** checks decisions were enforced and accurately reflected.

~~~mermaid
flowchart TD
    A[Actor or service request] --> B[PEP authenticates and identifies action]
    B --> C[PDP computes effective permissions]
    D[Identity, role/group, relationship] --> C
    E[Label, purpose, resource state, policy version] --> C
    F[Revoke ledger/version] --> C
    C --> G{Decision}
    G -->|DENY| H[Do not release data, audit metadata]
    G -->|REVIEW| I[Approval workflow]
    G -->|ALLOW + obligations| J[PEP filters rows/fields, masks, quotas]
    J --> K[API/DB/file/job access path]
    L[Revoke event] --> F
    L --> M[Invalidate caches, sessions, jobs]
    M --> B
~~~

### 8.1. Frontend PEPs are insufficient

Hiding the **Download** button, masking UI fields, or redirecting to login **does not block clients calling APIs directly**. Enforcement must sit at the server, database/query, worker, or file delivery point.

### 8.2. Uncertain policy evaluation states

If the PDP/PIP cannot verify current assignments or versions, never open raw access automatically. Depending on criticality, use **approved deny/review/fallback mechanisms** with observability and incident handling. Never default to “fail-open for performance” on sensitive data.

## 9. Revoking roles, groups, and business relationships

### 9.1. Group memberships and inherited roles

Groups may be nested or synced from identity systems. After removing a user from group A, they may still belong to group B with the same permission. Therefore:

1. Remove the exact grant/edge per the decision.
2. Recompute **effective permissions** across all sources.
3. Invalidate dependent caches.
4. Test target actions directly rather than merely counting memberships.
5. Review applications lacking automated sync with the identity source.

### 9.2. Revocation by assignment

An `actor → case` edge should carry **tenant, action, validity window, and purpose**. When a case transfers to someone else, workers must verify the actor still holds a valid relationship.

### 9.3. Delegation

Delegated permissions can outlive the delegator’s own revocation if dependencies are untracked. Define:

- Whether delegated rights auto-expire when the delegator loses access.
- The delegator’s authority.
- Maximum duration and scope of delegated rights.
- Policy-driven cascade revocation mechanisms.
- Impact on recipients who already received data.

Never permit unbounded delegation solely because an actor holds read rights.

## 10. Revoking sessions and cookies

Login sessions may live in a **server-side session store** or as **signed/encrypted cookies**. Revocation depends on how requests are authenticated.

### 10.1. Server-side sessions

Sessions can be invalidated in the session store, yet check:

- Sessions across multiple devices.
- Distributed systems with session replicas/caches.
- WebSockets or long-lived subscriptions.
- Secondary apps using SSO yet maintaining their own sessions.
- Workers holding tokens acting on behalf of users.

Logging out on one device does not automatically prove other sessions ended unless the workflow requires it.

### 10.2. Browser/session UX

When a session expires, the server must block requests and return safe errors without sending more raw data. The frontend may clear local sensitive state to reduce display, yet **clearing local UI state is never proof all copies are gone**.

### 10.3. Long-lived connections

For WebSockets, SSE, or streaming requests, define **reauthorization** intervals or revocation-event handlers—never check once at handshake and feed sensitive data indefinitely.

## 11. Self-contained tokens, refresh tokens, and OAuth

A **self-contained JWT** may be accepted by resource servers once signature, issuer, audience, and expiration check out, **without querying current grant state**. Thus revoking permissions in a database does not necessarily block already-issued tokens.

### 11.1. Strategies and trade-offs

| Mechanism | How it supports revocation | Limitations |
| --- | --- | --- |
| **Short-lived access tokens** | Shrinks stale-token window | Does not revoke issued tokens immediately if validated offline |
| **Token introspection** | Resource server checks token status with authority | Latency, availability, introspection caching |
| **Token ID revocation/deny list** | Rejects specific still-valid tokens | Requires store/propagation, TTL, memory |
| **User/session permission version** | Rejects tokens/claims from older versions | PEPs must check versions and synchronize |
| **Refresh token revocation** | Stops minting new access tokens via old refresh grants | Current access tokens may stay valid |
| **Key rotation** | Invalidates credentials under old keys within scope | Blast radius and risk of breaking valid sessions |
| **Narrowly scoped token exchange** | Issues tokens for exact purpose/resource | Does not replace revocation and runtime policies |

No single choice fits everywhere. Sensitive internal APIs may demand online state checks; lower-risk paths can balance latency and TTL, provided the **expected revocation effective window** is documented.

### 11.2. Valid JWT signatures do not prove current permission

A token claim `role=Support` reflects state at issuance time only. If the user just lost an assignment, **resource servers must verify active permissions/relationships** or consume reliable revocation versions. Never treat an unexpired token as a substitute for policy.

### 11.3. Avoid logging tokens

Never write **Authorization headers, refresh tokens, signed URLs, or cookies/session IDs** into audits, traces, tickets, or metrics. Log minimal reference/policy decision metadata sufficient for diagnostics.

## 12. API keys, service accounts, and machine identities

Service-to-service flows lack interactive user sessions. When revoking a partner, inspect:

- Active API keys and old aliases/versions.
- Client credentials/grants and resource scopes.
- Service account roles across databases, storage, queues, and BI.
- Secrets in CI/CD and older deployments.
- mTLS certificates or other identities if used.
- Signed request keys and webhook credentials.
- Key backups/rotations.
- Running jobs, pending queues, scheduled exports.
- Whether the partner holds **another credential** reaching the same rights.

### 12.1. Revoke differs from rotate

**Revoke** stops accepting old credentials; **rotate** issues new credentials per workflow. When compromise is suspected, evaluate **both blocking the old credential and safely replacing it for valid tasks**, never merely issuing a new key while the old key keeps working.

### 12.2. Avoid shared accounts

A service key shared across partners forces revoking one partner to break all of them. **Separate identities and scopes per workload/partner** enable precise revocation and smaller blast radius.

## 13. Object storage, signed URLs, and file download permissions

Exports, images, PDFs, ZIPs, and verification files are often served via **object storage** or **signed URLs**.

### 13.1. Permissions at issuance and at download

A proper download flow:

~~~mermaid
flowchart TD
    A[Recipient requests file download] --> B[Authenticate recipient]
    B --> C[Check actor + job + tenant + purpose]
    C --> D[Check revoke/version + expiry + field/label]
    D --> E{Access allowed?}
    E -->|No| F[DENY, audit metadata]
    E -->|Yes| G[Private object / controlled download]
    G --> H[Log decision + download status]
    I[Revoke file grant] --> J[Invalidate download grants]
    J --> D
~~~

**Unguessable object keys do not replace authorization.** If clients can fetch objects directly without backend ACL or signature checks, updating an app grants table may be insufficient.

### 13.2. Already-issued signed URLs

A bearer signed URL can be forwarded and usually works as long as signature validation, expiry, and backend/storage policies hold. Revoking early requires **storage-supported mechanisms** like changing access conditions, moving/deleting objects, disabling issuers, carefully scoped key rotation, or moving to a **download proxy enforcing checks on every download**.

Never promise that **deleting a `share_grant` row in the app immediately invalidates all issued signed URLs** if the object path never consults the app.

### 13.3. Deleting objects is not always appropriate

If a source file must stay under retention/hold, never delete it simply to revoke downloaders. Update **ACLs, object access layers, or variant release rights**, keeping the asset protected. Separate **revoking file access** from **deleting files**.

### 13.4. Downloads that already left the system

After downloading, recipients can keep files, print, screenshot, or upload elsewhere. Distinguish **preventing new downloads** from **governing copies at recipients**, maintaining notification/deletion procedures under recipient terms where applicable.

## 14. Permission caches, CDNs, and eventual consistency

Applications often have multiple caches:

| Layer | Cached item | Post-revocation risk |
| --- | --- | --- |
| Identity cache | Role/group memberships | Retains old roles |
| PDP decision cache | ALLOW for actor/action/resource | Keeps granting from stale results |
| Relationship cache | Actor `assigned_to` case | Misses assignment changes |
| Resource read cache | Sensitive record/field values | Client reads from cache despite new deny |
| CDN/object cache | Distributed files or responses | Continues serving |
| Session cache | Authentication state, device | Revoked session stays active |
| Consumer/offline cache | Copies in other apps | Source cannot disable all copies instantly |
| Search/BI cache | Datasets or query results | Stale results remain viewable |

### 14.1. Combined strategies

- **Versioned permissions:** increment versions per actor/tenant/grant on every change.
- **Event invalidation:** push updates to PEPs and caches.
- **Bounded TTLs:** cap stale windows if events drop.
- **Revalidation at sensitive points:** `read_raw`, `export`, `download`, `share_external` demand higher freshness.
- **Policy-driven graceful degradation:** never open raw access when rights cannot be verified.
- **Target-level verification:** test endpoints through load balancers, regions/clusters, and active sessions.

### 14.2. TTL is not a guaranteed revocation moment

If a permission is revoked while the PDP cache has a 5-minute TTL, **an access window can persist until cache expiry or invalidation**, depending on implementation. Publish **revocation SLAs** based on real tests across propagation, caches, and tokens—not merely the shortest TTL.

### 14.3. Versions need authoritative sources and ordering

If a cache sees a newer version while a stale grant update arrives with a higher number due to bugs or multiple sources, simple version comparison fails. Define **authoritative ordering** and conflict, duplicate, and missing-event handling.

## 15. Revoking permissions while async jobs are running

An export or batch job may be approved at creation time, yet the actor loses permission before completion.

~~~text
T1: User is approved to export case A
T2: Job is QUEUED
T3: User's assignment to case A is revoked
T4: Worker starts generating CSV
T5: File READY
T6: User downloads file
~~~

If the worker trusts the T1 ALLOW blindly, the file can be built and released after T3 even though the need ended.

### 15.1. Multi-point revalidation

- **At intake:** actor rights, purpose, recipient, volume, labels.
- **Before worker reads data:** check assignment/grant versions and contracts.
- **During long jobs:** handle cancellation/revocation events; monitor actual data volumes.
- **Before publishing READY:** rights/scope remain valid and output matches schema.
- **At download:** active download rights per job, actor, and recipient.
- **On retries:** never treat the initial request’s stale decision as immutable.

### 15.2. Race windows and TOCTOU

**Time-of-check/time-of-use** arises when rights change between check and execution. Hard-to-reverse actions like **releasing files, sending webhooks, or streaming data** need matching check boundaries, version/precondition guards, and cancellation. You cannot guarantee halting bytes already sent before revocation; state verified scope and limits explicitly.

### 15.3. Cleaning up artifacts post-revocation

If a job built temporary files, workers must clean up or quarantine per policy, avoiding orphaned objects with old ACLs. For artifacts subject to retention obligations, manage permissions separately rather than deleting blindly.

## 16. Time-based revocation, JIT, and emergency privileges

**Just-in-time access (JIT)** grants narrow rights at the moment needed with automatic expiration conditions, reducing manual revocations and lingering out-of-task privileges.

A JIT grant can bind:

~~~yaml
grant_ref: GRANT-DEMO-041
actor_ref: USER-DEMO-018
action: read_sensitive_case_evidence
resource_scope_ref: CASE-DEMO-023
purpose_ref: approved_case_review
valid_from_ref: approved_case_start
expires_at_ref: approved_review_window_end
approved_by_ref: REVIEWER-DEMO
revoke_on:
  - case_closed
  - actor_unassigned
  - classification_upgrade_requires_new_review
  - identity_disabled
~~~

This is an illustrative representation, not a ready-made policy engine. **Real timestamps and triggers** must be confirmed via organizational workflows and policies.

### 16.1. Break-glass

Emergency access may be required for critical operations, yet should include:

- Real identity and commensurate strong authentication.
- Purpose and incident justification.
- Minimal scope and short procedural duration.
- Sufficient audit metadata.
- Notifications/post-use review.
- Automatic condition-based revocation where possible.
- Verification that no temporary sessions/tokens/grants linger afterward.

**Break-glass must not be a client toggle bypassing all policies**; it is a separate approved workflow.

## 17. Revoking when purpose, labels, or data states change

Permissions can become invalid even when actors and roles remain unchanged:

- Original purpose ends.
- Related consent or processing conditions change under applicable policy.
- Asset receives a more sensitive label after review.
- Inaccurate data is temporarily restricted from use.
- Case transfers owners or tenants.
- Recipient loses its assigned task.
- A data element was needed only during an earlier workflow stage.

### 17.1. Labels do not directly express permissions

**Confidential** is a protection level, not “everyone with Confidential clearance can read.” Permissions still evaluate **purpose, action, need-to-know, row/field scope, and current session**.

### 17.2. Missing/conflicting labels

If a field is unclassified or catalogs/scanners conflict, never default to Public or continue legacy grants blindly. **Temporarily restrict raw access or route for review** by risk while preserving approved paths for critical operations.

### 17.3. Consent/choice is not a system-wide access toggle

Where a processing flow relies on valid user choices, preference changes may require stopping that processing. Yet **not all activities rely on the same consent mechanism**; evaluate lawful basis, data types, and applicable obligations. Never wipe entire records or stop critical services from one flag alone.

## 18. Retention, legal holds, and deletion after revocation

**Revocation** generally executes immediately once permissions end, whereas retention governs whether data **must still be kept**.

| Situation | Revocation | Data disposition |
| --- | --- | --- |
| Employee leaves case | Revoke case access | Source records follow source policy |
| Delivery ends | Revoke courier’s raw contact access | Caches/files per lifecycle; records per separate rules |
| Document under preservation hold | Do not allow routine access | Keep exact evidence in controlled scope |
| Export expired | Block new downloads | Objects follow lifecycle; external copies handled separately |
| Valid individual deletion request | Restrict processing during review if needed | Check deletion scope and exceptions/obligations |
| API key leaked | Block credential and narrow access | Do not automatically delete business data |
| Inaccurate data detected | Restrict actors/consumers from using wrong values | Correct/unlink/delete per quality workflow |

### 18.1. Access revocation is not a retention exception

An evidence-preservation exception may require keeping originals while barring routine actors from reading them. Conversely, revoking permissions does not cancel record-retention duties. **Data may have to be kept while no longer usable for the old purpose.**

### 18.2. Backup restores

Backups can restore stale ACLs or old grants/versions. Restore procedures must **synchronize identities, revocation ledgers, policy versions, and latest decisions** before reopening sensitive paths. Never resurrect revoked permissions simply because a backup snapshot carries old grants.

## 19. Revocation in databases and data warehouses

Blocking an actor in the app while BI accounts, notebooks, SQL consoles, or object stores still allow full-table queries leaves API revocation incomplete.

| Access point | Controls to evaluate |
| --- | --- |
| Application APIs | AuthN, PDP/PEP, row/field authorization |
| Database accounts/roles | Privileges, views, row-level security where suitable |
| Data warehouse/BI | Dataset grants, export permissions, service identities |
| Search services | Index query rights and tenant/field filtering |
| Object storage | ACLs, bucket policies, temporary credentials |
| Notebooks/ETL | Dataset rights, jobs, secrets, egress |
| Admin consoles | Privileged rights, audits, and JIT |
| Backup consoles | Access/restore rights separated from apps |
| Monitoring logs | Roles viewing logs, raw captures, and file artifacts |

**Revoking in the identity provider does not revoke local database privileges if apps/warehouses lack synchronized integration.** Inventory and verify every enforcement point.

### 19.1. DB privileges independent of stored user data

Running `REVOKE` on a database privilege can constrain an application account, yet does not replace **row/field/business authorization** for users sharing one service account. Enforce at both **application paths** and **direct access paths** per architecture.

## 20. Illustrative SQL: versioned grant revocation

Reference table:

~~~text
access_grants(
  grant_ref, tenant_ref, actor_ref,
  action, resource_scope_ref, purpose_ref,
  state, version, valid_until, created_at,
  revoked_at, revoke_reason_code
)
~~~

State transition query:

~~~sql
-- Illustrative standard SQL syntax.
-- Executing actor must be verified from session/server.
UPDATE access_grants
SET state = 'REVOKED',
    revoked_at = CURRENT_TIMESTAMP,
    revoke_reason_code = :approved_reason_code,
    version = version + 1
WHERE grant_ref = :trusted_grant_ref
  AND tenant_ref = :trusted_tenant_ref
  AND version = :expected_version
  AND state = 'ACTIVE';
~~~

### 20.1. Zero updated rows cannot be treated as success

If no rows update, it could mean:

- Grant was already revoked (**idempotent replay**).
- Version changed.
- Grant belongs to another tenant.
- State is no longer `ACTIVE`.
- `grantRef` does not exist.

Distinguish causes from trusted sources without leaking the existence of others’ grants. Never emit **`REVOKED` succeeded** from an unverified failed update.

### 20.2. Transactions and outbox

Within the same transaction:

1. Verify actor holds revocation authority and preconditions hold.
2. Update grant/assignment/version.
3. Record minimal decision metadata.
4. Write an **outbox event** for PEPs/workers.
5. Commit; dispatcher publishes and retries events.

An outbox reduces **DB-revoked yet event-lost** gaps, though it does not prove every receiver applied it. Consumers need idempotency, retries, and verification.

## 21. Spring Boot: designing current-permission checks

The Java snippet below illustrates **checking grants and relationships at request time**, not a complete runnable app.

~~~java
public record AccessRequest(
    String actorRef,
    String tenantRef,
    String action,
    String resourceRef,
    String purposeRef
) {}

public record AccessDecision(
    boolean allowed,
    String policyVersion,
    String reasonCode
) {}

public interface AccessPolicyEvaluator {
    AccessDecision evaluateCurrent(AccessRequest request);
}

public final class RestrictedDocumentService {
    private final AccessPolicyEvaluator policy;
    private final DocumentRepository documents;

    public RestrictedDocumentService(
            AccessPolicyEvaluator policy,
            DocumentRepository documents) {
        this.policy = policy;
        this.documents = documents;
    }

    public DocumentSummary readCaseDocument(
            AuthenticatedActor actor,
            String caseRef,
            String documentRef) {

        // Actor identity and tenant come from authentication;
        // never trust client-sent actorRef/tenantRef.
        var request = new AccessRequest(
            actor.ref(),
            actor.tenantRef(),
            "read_case_document",
            documentRef,
            "assigned_case_review"
        );

        var decision = policy.evaluateCurrent(request);
        if (!decision.allowed()) {
            throw new AccessDeniedException("Access denied");
        }

        // Query must check caseRef/documentRef and tenant,
        // and return only fields per approved contract.
        return documents.readAuthorizedSummary(
            actor.tenantRef(), caseRef, documentRef
        );
    }
}
~~~

`DocumentRepository`, `AuthenticatedActor`, and `DocumentSummary` are illustrative types. Real implementations must handle case–document joins, row-level authorization, versioning, caching, reassignment updates, PDP failures, and leak-free error responses.

### 21.1. Spring Security does not auto-revoke issued JWTs

Declaring authenticated routes or method security does not expire an old JWT when a role is revoked if the system trusts token claims alone. Design appropriate **current-permission sources, introspection/version/revocation checks**.

### 21.2. Enforcement points belong close to data

Controller method checks are one layer. Protect other paths too: **background workers, export APIs, DB/queries, download proxies, and job schedulers**. Never build a helper used only by the UI assuming all accesses pass through it.

## 22. End-to-end revocation pseudocode

~~~text
function requestAccessRevoke(operatorToken, targetRef, scope, reason):
    operator = authenticateOperator(operatorToken)
    target = resolveTrustedActorOrService(targetRef)

    if not authorizeRevocation(operator, target, scope):
        return SAFE_DENY

    current = loadEffectiveGrantPaths(target, scope)
    impact = evaluateCriticalWorkflowsAndDataLabels(current, scope)

    plan = buildScopedRevocationPlan(
        target, scope, reason, impact,
        affectedSessionsAndTokens(target),
        affectedJobsAndFiles(target, scope)
    )

    verifyAuthorityAndEmergencyRouteIfNeeded(plan)

    transaction:
        assertGrantVersionAndTenant(plan)
        revokeSelectedGrantPaths(plan)
        recordNewAccessVersionAndDecisionMetadata(plan)
        appendRevocationOutboxEvent(plan)
    commit

    invalidateTrackedSessionsAndCredentials(plan)
    cancelOrRevalidatePendingJobs(plan)
    dispatchRevokeToPEPsAndConsumers(plan)

    for enforcementTarget in plan.targets:
        verifyDenyForActorActionResource(enforcementTarget, plan)
        recordTargetState(enforcementTarget)

    if anyTargetStillAllowsAccess(plan):
        markPartialAndEscalate(plan)
    else:
        markVerifiedWithinDefinedScope(plan)

    return statusWithoutSecretsOrRawCustomerData(plan)

# Real designs must handle duplicates, races,
# stale tokens, offline copies, long-lived streams,
# availability, and compensating actions on failure.
~~~

### 22.1. Revocations need immutable scope

Never run a broad `revoke all` based solely on a client-sent list of actors/tenants. Once approved, plans should bind **`grantRefs`, resource scope, reason, effective time, and decision version**. If scope widens, re-review rather than reusing the old approval.

### 22.2. Verifying one PEP does not complete the whole system

One endpoint returning 403 does not stop an already-issued download URL from working. `VERIFIED` status must record **which target, which action, which resource, and when**; uninspected gaps must be stated explicitly.

## 23. Revoke events, tombstones, and ordering changes

A revoke event can carry metadata:

~~~json
{
  "eventType": "AccessGrantRevoked",
  "eventRef": "EVENT-DEMO-230",
  "grantRef": "GRANT-DEMO-041",
  "actorRef": "USER-DEMO-018",
  "resourceScopeRef": "CASE-DEMO-023",
  "decisionVersion": 12,
  "action": "INVALIDATE_GRANT",
  "policyRef": "access-revoke-v3"
}
~~~

Never include raw phones, addresses, documents, tokens, or full role graphs in events merely to announce revocation.

### 23.1. Consumers must block stale replays

~~~text
GrantApproved(v10)
GrantRevoked(v12)
GrantChanged(v11)  # arrives late

A consumer that already saw v12 must not apply v11 and reopen access.
~~~

**Event version** checks help block stale updates, paired with event-source authentication, gap handling, and authoritative reconciliation. Never accept a spoofed `GRANT` event merely because its version number is high.

### 23.2. When permissions are re-granted

If an assignment is re-approved after revocation, create a **new decision with fresh scope/version**—never delete old audit records or reuse revoked tokens. Reviews must confirm the new purpose is genuine and does not accidentally grant broader raw rights than before.

### 23.3. Lost events

If a revoke event is lost, TTLs/periodic reconciliation or online policy checks at sensitive points must bound staleness. Latency-sensitive flows need commensurate synchronization rather than relying purely on eventual broker delivery.

## 24. Bulk exports, scheduled jobs, and high-volume access

`read_one` differs from `bulk_read`, `export_detail`, `export_raw_sensitive`, and `share_external`. Revocation may require stopping harvesting via pagination, GraphQL, BI, or scheduled jobs.

| Activity | What to revoke/control |
| --- | --- |
| Paginated list APIs | Effective row/field/purpose rights on every request |
| `QUEUED` bulk exports | Prevent jobs from running after grant ends |
| `GENERATING` workers | Revalidate and cancel/clean up where suitable |
| `READY` exports | Block unauthorized downloads; check object lifecycle |
| Scheduled reports | Disable/revise schedules when owners/recipients become invalid |
| BI underlying-data downloads | Dataset roles and export scopes |
| GraphQL nested data | Field/row authorization and query budgets |
| Database dumps | Privileged accounts and specific purposes |
| Export service tokens | Block old tokens/keys and bound alternate paths |

### 24.1. Pagination does not replace permissions

An actor revoked from a case must not continue paging through results using a previously issued cursor. Bind cursors to **actor, scope, version, and timestamp**, or verify current permissions on every page request.

### 24.2. Download rights can expire before file retention

Files may require retention for accountability while a transferred employee loses download access. **File TTL and grant validity** are independent policies.

## 25. External partners and onward sharing

Recipients may hold data inside their own systems. Revocation at the source spans multiple tiers:

1. Stop issuing new data/API responses.
2. Disable keys, delegated grants, or managed sharing paths.
3. Halt scheduled jobs from sending more files.
4. Identify copies **already stored by the recipient** and handling terms.
5. Notify recipient to stop use/delete/restrict where workflows/contracts apply.
6. Identify subrecipients/subprocessors that received onward data.
7. Track `ACK`/`APPLIED`/`VERIFIED` states with evidence.

### 25.1. ACK does not mean data was deleted

| State | Meaning |
| --- | --- |
| `NOTIFIED` | Request communicated |
| `ACKNOWLEDGED` | Recipient acknowledged receipt |
| `APPLIED` | Recipient stated action completed |
| `VERIFIED` | Corresponding evidence within inspectable scope |
| `PENDING / UNREACHABLE` | Unverified; requires follow-up |
| `CONFLICT_REVIEW` | Recipient has conflicting obligations/conditions needing review |

An HTTP 200 webhook response does not prove files were deleted from laptops, backups, or all subrecipients.

### 25.2. Do not blindly expand revocation into deleting all partner records

Recipients may have their own verified retention duties. Distinguish **stopping further intake, stopping use for the old purpose, restricting access, and deleting per lifecycle**, avoiding blanket deletion orders before resolving conflicting conditions.

## 26. Offline devices, mobile apps, and client copies

When couriers cache data for offline work, the server may revoke assignments before the device receives updates.

Controls to consider:

- Cache offline **only currently assigned trips** and strictly needed fields.
- Task-based expiration, local encryption/OS protections where suitable.
- Policies curbing unnecessary exports/copying.
- Syncing current permissions when devices reconnect.
- Clearing local caches per lifecycle and on shift end/logout.
- Bounding offline session lengths and sensitive data readability.
- Handling lost devices, extended disconnections, and emergencies per threat model.
- Never logging raw data to mobile crash logs/analytics SDKs.

### 26.1. Never promise instant remote wipe for disconnected devices

While a device is offline, the source **cannot immediately delete or disable offline copies**. Revocation SLAs must state this limit alongside risk-reducing controls. Limit which fields can be cached offline initially instead of relying solely on remote revocation.

### 26.2. Critical operations need fallback paths

Staff performing safety-critical work may need data during network outages. Avoid destructive “wipe all caches immediately” models if valid tasks remain active. Design **approved scope, duration, granularity, and emergency mechanisms** rather than permanent open access.

## 27. Auditing revocations without creating extra sensitive copies

Useful audits must answer:

- Who requested, who approved, and who was the target actor?
- Which grants, actions, assets/cases, and purposes changed?
- When did revocation take effect and at which version?
- Which PEPs/consumers were notified and tested?
- Do any tokens/sessions/downloads/jobs remain active?
- What discrepancies, exceptions, SLAs, and remediations exist?
- Who verified outcomes and within what scope?

Example:

~~~json
{
  "event": "access.revoke.verified",
  "revokeRef": "REV-DEMO-021",
  "targetActorRef": "USER-DEMO-018",
  "scopeRef": "CASE-DEMO-023",
  "action": "read_case_document",
  "reasonCode": "ASSIGNMENT_ENDED",
  "policyRef": "access-revoke-v3",
  "decisionVersion": 12,
  "verificationTarget": "document-api",
  "result": "DENY_VERIFIED"
}
~~~

Never log tokens, passwords, raw phones, addresses, or files into audits. **Case and actor IDs remain linkable to people**, so audits need their own permissions, retention, and purpose.

### 27.1. Revocation errors must not leak secrets

When a grant does not exist or belongs to another tenant, design error responses to prevent **IDOR and account/resource enumeration**. Never reflect access tokens or others’ permission lists into debug logs.

## 28. Monitoring and handling revocation failures

Detection signals:

| Signal | Possible meaning | Response |
| --- | --- | --- |
| API still returns 200 after effective revoke | PEP/cache/token not updated | Restrict temporarily; inspect policy path |
| Download URL still works | Object/storage path skips reauthorization | Disable delivery channel or update object access |
| Worker keeps generating files post-revoke | Job checked only at request time | Cancel/revalidate and clean up artifacts |
| Group permission lingers | Another grant path exists | Recompute effective permissions |
| Token stays valid | Stateless validation or introspection cache | Re-evaluate token revocation strategy |
| Revoked event sits in DLQ | Propagation failed | Retry/reconcile; limit sensitive rights |
| Account disabled while DB console still works | Local credentials/roles unhandled | Revoke in that exact system |
| Offline app retains data | Device not yet synced | Apply lifecycle, record limits, compensating controls |
| Provider only ACKed | Execution unverified | Follow up via appropriate owner |
| Backup restore revives grants | Stale registry/version | Reconcile before opening traffic |

### 28.1. When revocation involves compromised credentials

Activate incident response: disable old credentials, inspect relevant access logs, rotate replacements, limit download rights, and scope accessed data. Never delete evidence logs or business databases while locking down permissions.

## 29. Quality metrics for access revocation

| Metric | Question | Limitation |
| --- | --- | --- |
| Time to effective deny | Post-decision, how fast do target paths return DENY? | Must state targets and measurement method |
| Percentage of revoke targets verified | How many PEPs were checked? | Excludes external files outside systems |
| Stale ALLOW decisions post-revoke | Which caches retained old rights? | Requires live path testing/monitoring |
| Token lifetime exposure window | How long are old credentials still accepted? | Varies by token/resource server type |
| Orphan grants | Actors without tasks still holding grants? | Requires knowing live workflows |
| Unterminated privileged sessions | Break-glass/JIT still alive? | Do not infer from dashboard logins |
| Jobs started post-revoke | Async pipelines violating revocations? | Must bind to decision versions |
| Downloads post-revoke | Were extra copies issued? | Does not measure pre-revoke copies |
| Revoke events in DLQ | Is propagation stuck? | Low count does not prove completeness |
| Pending external recipients | Which recipients lack confirmation? | ACK and VERIFIED differ |
| Restores with stale grants | Did backups revive permissions? | Requires restore drills |
| Excess access retained post-assignment | Is least privilege enforced? | Proper scoping needed to avoid false positives |

**Counting more revocations is not an achievement in itself.** The goal is **ending unnecessary or invalid access on time, within exact scope, and verifiably**, while preserving valid operations.

### 29.1. Defining SLAs per access path

A sound SLA distinguishes authority updates, live tokens, PEP caches, background jobs, file URLs, offline apps, and partners. Never bundle them into a single “instant revocation” promise if the architecture cannot execute or measure it.

## 30. End-to-end test suite

| Test case | Expected result |
| --- | --- |
| User leaves case | `read_raw` API denied per assignment |
| User holds Support role after case closes | Cannot read case record via generic role |
| Direct grant revoked while group grant stays | Effective permissions accurately assessed; never report full revocation prematurely |
| User removed from nested group | Loses group-derived actions |
| Role revoked while old JWT unexpired | Sensitive points still block per version/introspection/designed path |
| Refresh token revoked | Cannot mint new access tokens via old grant |
| Old access token on another resource server | Outcome matches documented revocation strategy and SLA |
| Session store invalidated | In-scope sessions stop serving |
| Open WebSocket | Stops streaming sensitive data upon revocation condition |
| Partner API key revoked | Old credential fails; no alternate key bypasses scope |
| Job queued before revocation | Does not begin unauthorized data export |
| Running job | Revalidates/cancels; never publishes wrong file |
| File `READY` before revocation | No new downloads via controlled points |
| Unexpired signed URL | Tests actual storage/proxy controls rather than assuming app revoke suffices |
| Object under preservation hold | Stopping downloads does not delete preserved evidence |
| Old pagination cursor | Cannot continue harvesting post-revocation |
| Search/BI console | No equivalent bypass path remains |
| Tenant or case owner changes | No cross-scope reads |
| Duplicate revoke event | Idempotent consumer |
| Stale event arrives after newer revoke | Never restores stale grant |
| Cache invalidation dropped | TTL/reconciliation bounds staleness per policy |
| PDP unresponsive | Never widens raw access by default |
| Temporary break-glass expires | Temporary rights and sessions end |
| Partner only ACKed | Never auto-marks all copies VERIFIED |
| Offline device misses revoke | Documented limits and compensating controls apply |
| Backup restore | Does not restore old permissions before policy checks |
| Accessing PII-bearing logs | Log reader roles also controlled |
| Revocation audit | Contains no raw tokens or customer data |
| Unauthorized user sends revoke command | Denied with no side effects |
| Revoking actor in another tenant | Does not disclose existence or alter grants |
| Re-revoking already-revoked grant | Idempotent; never recreates permissions |

### 30.1. Given–When–Then

~~~text
Given:
  - employee A is assigned CASE-DEMO-023
  - policy permits read_case_document while case is open
When:
  - A's assignment is revoked and permission version increments
Then:
  - document API denies new access by A
  - A's cursors and cached authorizations do not reopen access
  - related jobs/file downloads revalidate
  - audit records scope, decisionVersion and target verification

Given:
  - JWT access token issued before revocation
  - actor lost raw document permission
When:
  - actor reuses JWT at sensitive endpoint
Then:
  - system enforces current permission checking strategy
  - does not rely solely on pre-embedded role claims
  - returns no raw document in body or error

Given:
  - partner downloaded a PDF before grant revocation
When:
  - owner revokes share and download URL
Then:
  - blocks new downloads on controlled channels
  - does not claim the already-downloaded file vanished
  - handles received copies per retention/recipient obligations

Given:
  - backup holds old permission versions
When:
  - system is restored
Then:
  - loads current decisions/revocations before opening access
  - does not reactivate revoked grants
  - records evidence of checked enforcement points
~~~

Tests must span **identity provider → grant source → PDP/PEP → API/database → async workers → objects/downloads → providers/offline → backup restores**; testing one API returning 403 is insufficient.

## 31. Hands-on scenario: Revoking a delivery partner’s permissions

Platform schema:

~~~text
users(user_ref, tenant_ref, state, version)
shipments(shipment_ref, tenant_ref, order_ref, state)
assignments(assignment_ref, user_ref, shipment_ref, active)
access_grants(grant_ref, actor_ref, action, scope_ref, state, version)
export_jobs(job_ref, actor_ref, scope_ref, state, object_ref)
document_objects(document_ref, order_ref, storage_ref, classification)
~~~

Initial workflow:

1. Courier A is assigned shipment `SHIP-DEMO-021`.
2. The app lets A view addresses, contact numbers, and documents for the shipment.
3. Daily CSV reports can be exported from the portal under the Courier role.
4. A signed URL is issued to view the delivery confirmation PDF.
5. The mobile app caches active shipments for offline work.
6. A JWT API token expires independently of assignments.
7. An export job is `QUEUED` when the shipment completes.
8. Partners share one common service key across multiple staff.
9. The warehouse and logs hold data unnecessary for delivery.
10. Backups store assignment versions from before shipment completion.

### 31.1. Revocation event

Once the system verifies **shipment completion**, actor A **no longer needs raw contacts and documents for that task**. However, a proof-of-delivery document may require retention under verified retention/holds, while analytics needs only aggregates.

### 31.2. Existing flaws

| Point | Flaw or risk | Remediation |
| --- | --- | --- |
| Assignment | Only updates UI completed status | Revoke edge in source of truth |
| JWT | Courier role claim persists | Check relationship/permission version |
| API | Document read endpoint skips shipment check | Add row/action/purpose PEP |
| Export job | Approved pre-revocation | Revalidate before generating and publishing |
| Signed URL | Still unexpired | Evaluate storage enforcement/proxy or revocation mechanism |
| Mobile offline | Cache retains addresses | Trip-based lifecycle, sync/revoke, offline risk limits |
| Shared service key | Unknown which partner user acted | Per-workload identity, precise scope revocation |
| Warehouse | Raw contacts readable by BI | Role/dataset minimization and revocation |
| Logs | Raw payloads in traces | Close logging path, cut raw data, apply access policy |
| Backups | Old grants can resurrect | Reconcile latest decisions post-restore |
| Proof PDF | May carry retention duty | Revoking downloads does not delete held assets |
| Other cases | Actor A may hold other valid assignments | Never strip legitimate out-of-scope access |

### 31.3. Per-trip grant design

~~~yaml
grant_ref: GRANT-DEMO-041
actor_ref: COURIER-DEMO-A
action: read_delivery_contact
resource_scope_ref: SHIP-DEMO-021
tenant_ref: TENANT-DEMO
purpose_ref: active_delivery
relationship_ref: ASSIGNMENT-DEMO-016
classification_scope: confidential_contact
validity:
  condition: shipment_state_is_active
revocation:
  trigger: shipment_verified_completed
  revoke_related_downloads: according_to_policy
  invalidate_cached_decisions: true
  reevaluate_pending_jobs: true
audit:
  policy_ref: delivery-access-policy-v4
  payload: metadata_only
~~~

Parameters are hypothetical; real systems must map workflows, authorization, and enforcement. **Never trust `shipment_state` from clients** when deciding revocation or reopening access.

### 31.4. Implementation plan

1. **Inventory** all read paths: portal, mobile, API, PDF, export, BI, logs, and partner keys.
2. Identify the source of truth for **assignments, shipment states, and grant versions**.
3. Define actions **`read_status`, `read_masked_contact`, `read_raw_contact`, `download_document`, `export_detail`**.
4. Build policies combining **tenant + active assignment + task state + classification + purpose**.
5. Revoke only the shipment’s assignment without deleting all of A’s roles.
6. Emit versioned revoke events and invalidate authorization caches.
7. Check sessions/JWTs at sensitive endpoints using the designed mechanism.
8. Cancel/revalidate pending export jobs; revoke downloads within controllable boundaries.
9. Block new file releases from the portal or via out-of-scope service keys.
10. Govern offline caches: wipe on completion/sync, with controls for disconnected devices.
11. Retain source documents per verified retention in protected storage with restricted readers.
12. Inspect warehouse/BI, search, logs, file exports, and recipient providers.
13. Test with synthetic fixtures; never attach raw customer data to tickets.
14. Post-restore, reconcile grants/versions/assignments before opening read paths.
15. Measure `VERIFIED` DENY paths and report `PENDING` targets honestly.

### 31.5. Acceptance criteria

- A cannot read raw contacts/documents for the completed shipment via API, portal, or download service once revocation takes effect per policy.
- Completing `SHIP-DEMO-021` does not cut A’s access to other still-assigned shipments.
- Old tokens do not reopen raw access via stale role claims.
- Pending exports release no out-of-scope data after revocation.
- Shared URLs are handled by real supported mechanisms, not merely deleting app grants.
- Previously downloaded files are documented as a revocation limit with recipient policies.
- Mobile offline caches are governed per threat model and actual device state.
- Preserved records are not mistakenly deleted; only read permissions are restricted.
- Audits/traces created by revocation contain no raw phones/addresses.
- Backup restores never revive old assignments or grants.
- Audits record only necessary actor/scope/version/reason/result metadata.
- `VERIFIED` claims cover only tested paths and assets.

### 31.6. Practice questions

1. Why is revoking the Courier role not always the best approach?
2. If a JWT signature is still valid, does that prove A still has permission?
3. How does revoking an assignment differ from revoking a session?
4. Why might an issued signed URL stay downloadable after deleting `share_grant`?
5. How should an export job `QUEUED` before permission loss be handled?
6. When should a PDF be retained while revoking the courier’s read permission?
7. Why can offline caches not always be remote-wiped immediately?
8. Which paths can bypass revocation on the main API?
9. What bug can a late-arriving revoke event cause?
10. What conditions qualify a target as `VERIFIED`?
11. How do you verify A retains access to other valid cases?
12. Why should raw tokens never be logged in audits?

## 32. Checklist before closing an Access revoke request

- **Identity:** Target actor and authorized requester verified.
- **Purpose:** Identified which purpose or relationship ended.
- **Grant paths:** Direct, role/group, ReBAC, delegation, and service identities checked.
- **Scope:** Specific tenant, resource, action, field, and timestamp defined.
- **Labels:** Sensitivity tiers and derived data considered.
- **Policy:** PDP and PEP share authoritative decision/version.
- **Sessions:** In-scope sessions handled per real architecture.
- **Tokens:** JWT/opaque/refresh/API key types and revocation limits identified.
- **Caches:** Invalidation/revalidation/TTL and stale ALLOW tests in place.
- **Streaming:** WebSockets/SSE/long-lived jobs handled.
- **Async:** Queued/running/published/downloaded jobs reauthorized.
- **DB/BI:** No direct bypass paths remain via roles, service keys, or warehouses.
- **Files:** Signed URLs, object ACLs, and download endpoints evaluated separately.
- **Copies:** Future access distinguished from already-received files/screenshots.
- **Recipients:** Partners/subrecipients tracked as `NOTIFIED`/`APPLIED`/`VERIFIED` properly.
- **Offline:** Device lifecycles, practical limits, and compensating controls defined.
- **Retention:** Preserved records not deleted accidentally; excess raw data not kept because revoked.
- **Logging:** Tokens, secrets, and raw personal data omitted from audits.
- **Emergency:** Break-glass grants expired with post-use reviews.
- **Races:** Version/precondition checks and duplicate/stale event handling in place.
- **Restores:** Revocation sources synced before opening recovered systems.
- **Tests:** Negative tests cover APIs, workers, URLs, role paths, caches, and backups.
- **Evidence:** `effective_at`, target `verified_at`, and unverified limits recorded.
- **Prevention:** Automated task-based/JIT revocation configured where suitable.

## 33. Summary

**Access revoke** terminates **access or sharing rights that are no longer needed or valid** by actor, action, asset, purpose, label, relationship, and time. It is a vital component of **lifecycle data minimization**, yet does not mean deleting source data or erasing all distributed copies.

A reliable workflow is **identify grant paths and scope → verify authority → update versioned source of truth → emit revocation/update PEPs → invalidate related sessions/tokens/keys and caches → revalidate jobs/files/streams → inspect direct paths and recipients → reconcile restores, retention, and copies → test DENY per target → record evidence and limits**.

A system meets requirements when **it no longer serves data to expired permissions within controlled boundaries**, while **preserving valid tasks, protecting retained assets, minimizing excess copies, and honestly stating revocation limits on tokens, offline devices, and downloaded files**.
