# Legacy System Decommissioning

## 1. Why is decommissioning a legacy IAM system a dedicated security phase?

An enterprise migrates from an old identity management platform to a new **Identity Provider (IdP)** and IAM lifecycle governance system. Users can sign in with the new SSO, new employees get accounts automatically, and the old admin console receives almost no visits.

The project team proposes shutting down the old identity servers right away to cut costs. However, an inventory reveals:

- An internal app still authenticates via the old directory's LDAP.
- Several cloud admin accounts still hold trusts to the old issuer/role.
- The old SCIM connector still holds credentials powerful enough to create and disable SaaS users.
- An automated service still uses a service account and API key from the old system.
- Some previously issued sessions and tokens remain valid even after the new IdP took over login.
- Approval and revocation histories reside solely in the old database and have not been archived per policy.

**Legacy IAM decommissioning** is more than stopping services or deleting servers. It is the process of **confirming all needed functions and access paths have transitioned**, blocking invalid flows, handling data and secrets, revoking trusts, verifying zero remaining dependencies, and then stopping and disposing of old assets in a controlled order.

This lesson sits in the **IAM migration** chapter of the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE` module. The goal is applying **Joiner–Mover–Leaver (JML)** identity lifecycle management when changing infrastructure: preserving trustworthy identity sources, granting/updating/revoking permissions via IdP, SSO, SCIM, and RBAC/ABAC, accounting for service accounts, retaining audit evidence, and reducing **residual access**.

> **Principle:** A legacy IAM system is considered decommissioned only when every dependency is resolved, retained data is protected, old access paths are blocked, and outcomes are verified—not merely when nobody uses the old admin UI anymore.

## 2. Distinguishing cutover, retirement, decommission, and deletion

These terms mark distinct milestones:

| Concept | Meaning | What may still exist |
| --- | --- | --- |
| **Cutover** | Shift operational flows to the new IAM system | Old system retained for monitoring/rollback |
| **Read-only / quiesced** | Stop accepting new mutations in the old system; retain only reads or approved functions | Historical data, unremoved connectors, reconciliation tools |
| **Retirement / sunset** | Phase out functions and stop serving business operations from the old system | Archives, certain auxiliary operational components |
| **Decommissioning** | Disable and dismantle system components, permissions, connections, configs, infrastructure | Compliance archives and required evidence |
| **Deletion / disposal** | Erase data or destroy assets per policy | Records retained in separate archive systems |

A **successful cutover** does not guarantee readiness to **decommission**: old apps may still accept logins, credentials, or independent provisioning streams. Conversely, decommissioning does not mean deleting all logs and records that the organization is obligated to retain.

### Two goals to achieve simultaneously

1. **Do not disrupt valid business operations:** users and workloads continue authenticating, receiving/updating/revoking permissions, and recovering service per the new system's policies.
2. **Leave zero legacy attack surface:** old trusts, accounts, sessions, tokens, secrets, roles, and endpoints must not become bypasses around the new IAM policies.

## 3. Scope: What exactly must be decommissioned?

A "legacy IAM system" may encompass far more than a single server.

| Asset layer | Examples | Question before decommissioning |
| --- | --- | --- |
| **Identities and directories** | LDAP/AD, identity stores, group stores | Do identity mappings or permissions still depend on old data? |
| **Federated authentication** | SAML IdP, OIDC provider, federation gateway | Which relying parties/SPs still trust the old issuer? |
| **Internal authentication** | LDAP bind, Kerberos, RADIUS, VPN integration | Which clients still authenticate straight to old endpoints? |
| **Provisioning** | SCIM clients, API connectors, batch imports/exports | Who holds write access to accounts and groups at each target? |
| **Authorization** | Role/group engines, policy stores, ABAC attributes | Which apps still pull authorization decisions from old sources? |
| **Privileged access** | Admin accounts, PAM vaults, break-glass, cloud roles | Are any admin paths unmigrated or unrevoked? |
| **Non-human identities** | Service accounts, bot accounts, API keys, mTLS certs | Which workloads still use old credentials or trusts? |
| **Sessions and tokens** | Session stores, refresh tokens, signing keys, token issuers | Which tokens remain accepted; what is their maximum lifetime? |
| **Data and evidence** | Approvals, JML events, access reviews, audit logs | Which records need retention and independent retrieval? |
| **Operations** | Monitoring, backups, DNS, load balancers, firewalls, CMDB | Which systems still route to old components or rely on their reports? |

Clearly define **in-scope** and **out-of-scope**, owners, resolution plans, and verification status for every asset. If a component must stay temporarily because functionality cannot yet migrate, log it as a **time-bound, controlled exception** rather than quietly assuming it was retired.

## 4. Dependency inventory before shutting down the system

The aim is finding both known dependencies and "hidden" access paths omitted from architecture diagrams.

### 4.1. Inventory evidence sources

- Applications registered in the old IdP: SAML SPs, OIDC/OAuth clients, redirect URIs, audiences, issuers, and certificates.
- Configurations for LDAP/Kerberos/RADIUS or legacy authentication backends.
- Sign-in and API logs: which apps/clients still connect, frequency, latest request traces.
- SCIM connectors, provisioning API tokens, sync jobs, and batch schedules.
- Groups, roles, policies, and service principals still active in SaaS/cloud.
- Service catalogs, CI/CD configs, and app/workload owners.
- Firewalls/load balancers/DNS and network logs to spot endpoints still receiving traffic.
- CMDB, asset inventories, backup lists, and support schedules.
- Exception tickets/docs and operational notes from app owners.

**Note:** seeing zero recent access logs **does not prove** a dependency vanished. Quarterly tasks, disaster recovery flows, or rarely used apps may not fire during a short observation window. Combine evidence from configs, telemetry, owner confirmations, and controlled testing.

### 4.2. Dependency and migration outcome matrix

| Consuming system | Old dependency | New dependency | Owner | Verification evidence | Status |
| --- | --- | --- | --- | --- | --- |
| CRM | Old SAML IdP | OIDC/SAML via new IdP | CRM owner | Login, logout, JML, and permissions tested | Verified |
| Git | Old OIDC issuer | New IdP | Git platform owner | Subject mapping and roles reconciled | Verified |
| Legacy app | Old LDAP bind | New directory/API | App owner | Direct authentication tested | Pending |
| HR SaaS | Old SCIM client | New IAM connector | HR SaaS owner | Create/update/disable accounts with readback | Verified |
| Pipeline | Old secret | New workload identity | Platform owner | Job works; old secret revoked | Pending |
| Cloud | Old federation trust | New federation trust | Cloud owner | Role trust/policy review | In review |

This is an **illustrative table**. Status must reflect concrete evidence, not merely a stakeholder replying "migrated."

## 5. Mapping dependencies before and after migration

### 5.1. Legacy architecture

```mermaid
flowchart LR
    H["HRIS"] --> L["Legacy IAM / Directory"]
    L --> I["Legacy IdP"]
    I --> A["SaaS / SSO applications"]
    L --> P["Legacy provisioning connector"]
    P --> A
    L --> D["LDAP clients / internal apps"]
    L --> W["Service accounts / jobs"]
    I --> C["Cloud federation"]
```

Arrows represent more than network traffic; each arrow can carry **trust rights**, credentials, subject identifiers, or policy data.

### 5.2. Target architecture

```mermaid
flowchart LR
    H["HRIS / authoritative source"] --> N["New Identity lifecycle / IAM"]
    V["Service catalog / contract source"] --> N
    N --> I["New IdP"]
    I --> A["SSO apps"]
    N --> P["New SCIM / API connector"]
    P --> A
    N --> D["New Directory / internal apps"]
    N --> W["Workload identity / secrets lifecycle"]
    I --> C["New Cloud federation trust"]
    A --> R["Readback / reconciliation"]
    D --> R
    C --> R
    W --> R
    R --> U["Audit / monitoring"]
```

**Exit criterion:** all valid flows moved to the new architecture; obsolete old arrows are disabled or covered by approved exceptions. Target diagrams represent expectations; cross-check them against actual configs and live traffic.

## 6. Entry criteria for the decommission plan

Do not schedule shutting down the old system until minimum entry conditions hold:

1. **Owners and scope:** project owner, legacy system owner, target app owners, security, IAM ops, and go/no-go decision-maker assigned.
2. **Risk-scoped complete inventory:** old apps, connectors, workloads, trusts, tokens, accounts, data, and endpoints listed.
3. **New architecture operational:** authentication, provisioning, grants/revocations, privileged access, auditing, and monitoring live.
4. **Trustworthy identity mapping:** stable identity IDs and target account IDs verified, not matched solely by email.
5. **Retained data and history have a home:** archival plan, access controls, and retrieval capability ready.
6. **JML stays operational when old source stops:** Joiner, Mover, Leaver, and emergency exceptions have accountable owners.
7. **Test plan:** covers positive cases, negative cases, old tokens/sessions, and connector failures.
8. **Preservation/recovery plan:** identifies what can roll back, what cannot, and fail-forward procedures.
9. **Change window and comms:** schedule aligned with consuming apps, helpdesk, security, and business units.
10. **Go/no-go evidence:** checklists and authorized sign-off for state transitions.

If any critical condition fails, **delay or split decommissioning**—never let cost-saving pressure override unresolved dependencies.

## 7. Shifting authoritative identity and change authority

The decommissioning phase must never create two "sources of truth" writing data concurrently.

### 7.1. Source of truth per attribute

| Data / decision | Post-migration authoritative source | What to verify |
| --- | --- | --- |
| Employee status and departure date | HRIS | New IAM receives effective events |
| Contractor contract end date | Contract/vendor management | Accounts/roles carry valid expiries |
| Stable internal identifier | Designated identity registry | Mapping stays intact when email changes |
| Actual account status | Target app/IdP | New IAM reads back status |
| Roles and access policies | IGA/resource owner/policy authority | Grant rationale and approvals remain accurate |
| MFA/credential status | New IdP / auth system | Enrollment and recovery do not depend on old IdP |
| Workload ownership | Service catalog / delegated team | Every service account has a valid owner |
| Logs and historical records | Designated archive system | Retrievable without running old IAM |

**HRIS is not necessarily the source of every attribute.** For instance, token or session state is governed by issuers and resource servers in the respective architecture.

### 7.2. Dual-write hazards

During parallel execution, both old and new IAM updating SaaS groups can cause:

- Roles constantly overwritten.
- Old Mover events re-granting access revoked by the new system.
- Stale `active` state reopening a Leaver's account.
- Audits unable to tell which connector made the final change.

For every target, designate **one authoritative writer** at any given time. If two flows are needed during transition, explicitly define per-attribute ownership, ordering, idempotency, and write-conflict blocking.

## 8. Preserving Joiner–Mover–Leaver when shutting down the old system

### 8.1. Joiner: keeping onboarding intact

Ensure HRIS or valid source events reach the new IAM; identities are verified, accounts created in the right tenant, baseline RBAC/ABAC granted, and IdP/SSO operational.

**Required test:** create an authorized test identity, verify accounts appear in needed systems, check zero premature grants before effective date, and zero duplicate accounts.

### 8.2. Mover: revoking old access, not just granting new access

During migration, mapping differences between old and new roles/groups can double up permissions.

Example:

```text
Before migration:
  legacy_group = "ops_read"
  effective_entitlement = {logs.read}

After migration:
  new_role = "OpsViewer"
  effective_entitlement = {logs.read}

If both grant paths stay open:
  removing "ops_read" is insufficient to conclude logs.read was revoked.

Requirement:
  map permission sources, eliminate old grant paths,
  verify effective access at the target resource.
```

**Required test:** change a test account's department; confirm old roles are revoked in both IdP and apps, new access is granted with proper justification, and zero SoD violations occur.

### 8.3. Leaver: preventing legacy IAM from becoming a bypass

Post-cutover, a Leaver event must trigger:

- Blocking new logins in the current IdP.
- Deprovisioning target accounts via the new SCIM/API/connector.
- Revoking legacy roles, groups, and privileges if still present.
- Handling related tokens, sessions, credentials, PATs, SSH keys, or API keys within platform capabilities.
- Reconciling actual state, alerting and resolving target failures.

**Required test:** a test Leaver identity has zero access via **both the new system and old paths**; check apps with independent local accounts, open sessions, or unexpired tokens.

### 8.4. Never mark complete merely because the event was processed

Distinguish `event_received`, `policy_evaluated`, `provisioning_sent`, and `target_verified`. For Leavers, the security-meaningful milestone is **when actual access is blocked**, not merely when the queue drained.

## 9. Removing authentication, SSO, and federation dependencies

### 9.1. SAML Service Providers

For SAML applications, verify:

- The SP no longer points to the old SSO URL or old issuer entity ID.
- Metadata and signing/encryption certificates are configured for the new IdP per trust agreement.
- Audience, recipient/ACS URL, NameID mapping, and assertion lifetimes are tested.
- Logout or session expiration behaves per app design, not inferred from swapping IdPs.
- The SP no longer trusts the old issuer/certificate unless retained with valid justification.

### 9.2. OIDC / OAuth clients and resource servers

Verify:

- Issuer and discovery metadata, authorization/token/userinfo/JWKS endpoints.
- `client_id`, redirect URIs, logout URIs, audience/resources, scopes, and trusts.
- Mapping of `iss` and `sub` to stable identities/accounts; do not assume email is immutable.
- Validation policies for signature, issuer, audience, expiry, token type, and context.
- Resource servers stop accepting tokens from the old issuer outside approved transition windows.

**Security note:** turning off the old IdP does not invalidate all already-issued JWT access tokens. If APIs validate signatures using cached old keys and tokens are unexpired, the access path remains open. Establish policies for maximum lifetimes, revocation capabilities, key/trust retirement, and token rejection cutoffs.

### 9.3. LDAP/Kerberos/RADIUS and legacy applications

Look beyond web SSO. Internal apps, network appliances, jobs, or VPNs may connect straight to the legacy directory/authenticator.

Verify:

- Endpoints, hostnames, ports, service bind accounts, and trusts.
- Replacement authentication is configured and tested for both allowed and denied cases.
- Group/attribute data maps properly; changing directories does not elevate permissions.
- Fallback-only connections do not remain open policy bypasses.

If a replacement is not ready yet, log the dependency as a **blocker** or time-bound exception with compensating controls; never shut down blindly.

## 10. Retiring old SCIM connectors and provisioning rights

**SCIM 2.0** and API/connectors hold account-admin rights across many applications. An old connector with active credentials can re-create or re-enable accounts after the new IAM revoked them.

### Provisioning handover matrix

| Check item | Before disabling | After disabling |
| --- | --- | --- |
| Single writer | New connector authoritative within exact scope | Old connector cannot create/update/enable accounts |
| Identifiers | `externalId`/`id` mappings match system and tenant | Zero duplicate accounts or mis-links |
| Groups/roles | New sync rules equivalent or stricter | Zero old groups re-writing back |
| JML | Joiner/Mover/Leaver tested live | Zero unhandled pending backlogs |
| Credentials | Old tokens inventoried and owners assigned | Old tokens/secrets revoked/rotated |
| Monitoring | New system has alerts/error queues | Zero legacy jobs silently re-invoked |

### Execution sequence

1. Identify exact **applications and tenants** written by the old connector.
2. Stop new write requests from the old writer per approved cutover.
3. Drain or forward pending **backlogs** under control; never drop queues before triaging.
4. Test **create, update, deactivate, group membership** end-to-end on the new connector.
5. Reconcile actual account state and permissions.
6. Disable old scheduled jobs/connectors.
7. Revoke old connector API tokens, secrets, service accounts, and admin rights.
8. Verify from target applications that the old connector is no longer a valid write source.

**Never** just "disable the job" while leaving the admin API token active: the token remains an identity/permission attack vector if exposed.

## 11. Ending old permissions, roles, groups, and authorization paths

Migrating accounts does not finish migrating permissions. Role mappings may alter names and grant mechanisms.

### 11.1. Direct, indirect, and inherited access

A principal might be allowed to read data because of:

- membership in an old IdP group;
- membership in a new IdP group;
- a direct role assigned inside the SaaS app;
- permissions granted on a parent project or resource;
- an approved exception;
- an active token/session holding pre-cutover claims.

Removing an old group eliminates only **one** grant path. Inspect **effective access** per system capability, especially for sensitive data and privileges.

### 11.2. RBAC and ABAC

- **RBAC:** confirm old → new role/group mappings; do not carry over broad admin roles without justification.
- **ABAC:** confirm attributes such as `employmentStatus`, `department`, `region`, `tenantId` come from trusted sources with proper freshness and correct API consumption.
- **SoD:** confirm post-migration role combinations create zero conflicts, such as creating and self-approving transactions.
- **JIT/PAM:** time-bound privileged access must function in the new system and expire even after the old system stops.

### 11.3. Reconciling by principal and resource

```text
desired = permissions allowed in the new system
actual  = real permissions in SaaS/cloud/API

unexpected = actual - desired  # excess access to investigate/revoke
missing    = desired - actual  # missing access impacting business

Never conclude "no residual access" merely because an old role
is gone from one directory.
```

This is a simplified model: real systems have deny rules, resource hierarchies, dynamic entitlements, nested groups, and non-enumerable permissions. Supplement with appropriate testing methods.

## 12. Service accounts, workload identities, and non-human secrets

A frequent cause of decommissioning failure is **non-human identities (NHI)**: service accounts, bots, CI/CD, batch jobs, integration clients, or cloud workloads.

### 12.1. What to inventory

| Type | Legacy dependency sign | Action before decommissioning |
| --- | --- | --- |
| Service account | Old LDAP bind account, robot user | Map workload, migrate auth mechanism, revoke old account |
| OAuth client credential | `client_id` and secret at old issuer | Migrate client/trust, scope down, revoke old secret |
| API key / PAT | Key calling SaaS or Git | Rotate or issue new credential, revoke old key |
| SSH key | Automation or personal key | Update authorized access, revoke unneeded keys |
| mTLS certificate | Cert/CA issued by old issuer | Update trust, renew/revoke certificates per design |
| Cloud federation | Role trust pointing to old issuer | Update audience/subject conditions; remove old trust |
| Secrets vault | Old secrets still stored or replicated | Transfer ownership, restrict access, set rotation schedule |
| Scheduled job | Infrequent job calling old endpoint | Update endpoint, verify schedule and owner |

### 12.2. Choosing replacements

Prefer **workload identity federation** or short-lived credentials where supported. This reduces reliance on long-lived static secrets, while still requiring **least privilege**, owners, and trust controls.

For example, a pipeline that only downloads artifacts should not hold admin rights over all storage. Migration is the time to narrow scopes and eliminate ownerless credentials, not copy broad legacy rights straight over.

### 12.3. Do not delete active workloads by mistake

An employee who created a service account leaving the company does not mean the workload should stop. Distinguish:

- **Human owner changes:** transfer ownership, review personal credentials, keep justified workload running.
- **Workload truly decommissioned:** revoke identity/service principal, trusts, roles, keys, secrets, and verify zero remaining access.

## 13. Sessions, tokens, signing keys, and trusts: the hard-to-observe residual window

Once the old IAM stops issuing tokens, **previously issued tokens may stay valid** at target systems.

### Critical questions

- What is the maximum lifetime of old SSO sessions?
- Are access tokens self-contained JWTs or online-checked opaque tokens?
- Do resource servers cache old JWKS/signing keys?
- Do APIs enforce exact issuer and audience checks, or accept multiple issuers?
- Can refresh tokens still exchange for new tokens at the old issuer?
- Is session/refresh-token revocation or token introspection available when needed?
- Are there backup secrets/certificates/trusts missing from the inventory?

### Trust removal plan

1. Identify all **relying parties/resource servers** still accepting the old issuer/keys.
2. Document token-issuance stop time, maximum lifetimes, and revocation mechanisms.
3. Test the new system with the new issuer/audience.
4. Update each application to **stop trusting the old issuer** outside approved exceptions.
5. Verify old clients can no longer fetch new tokens/sessions and old tokens are rejected after the policy cutoff.
6. Revoke/rotate related client credentials, signing keys/certificates, and trusts per procedure.
7. Monitor requests using the old issuer/tokens; triage before shutting down the system.

**Caution:** deleting an old signing key from one host does not immediately stop all resource servers from accepting old signatures; many servers cache public keys. Verify at the token acceptance point. Conversely, abruptly wiping signing keys or metadata while valid tokens need graceful handling can cause outages; sequence actions by risk assessment and cutover plan.

## 14. Archiving records, auditing, and data obligations

Legacy IAM data may be mandatory evidence for audits, investigations, disputes, or compliance.

### 14.1. Data classification

| Data group | Examples | Handling |
| --- | --- | --- |
| Identities, historical accounts | User records, source IDs, mappings | Retain per policy; restrict access |
| Approvals and access requests | Who requested, who approved, timestamps | Store with searchability and linkage |
| JML events | Joiners, Movers, Leavers, and states | Preserve correlation/temporal context |
| Access/entitlement audits | Sign-ins, role changes, revoke outcomes | Integrity protection, appropriate retention |
| Policies and configurations | RBAC/ABAC rules, mapping versions | Archive to reconstruct historical decisions |
| Tickets and exceptions | Temporary rights, admin approvals, break-glass | Keep owners and closure decisions |
| Sensitive secrets/credentials | Passwords, tokens, signing private keys | Revoke/dispose separately; keep out of plaintext audit stores |
| Backups | Snapshots, databases, old configs | Access limits, retention, and disposal controls |

### 14.2. Ensuring independent retrieval

Before turning off the system, verify:

- Can an identity be looked up by both old and new IDs via historical mappings?
- Can you retrieve **who granted/revoked what permission, why, and when**?
- Do archived records include timestamps, timezones, sources, and policy versions?
- Have exported files/records been checked for integrity and proper read permissions?
- Can authorized staff retrieve info **without booting the old IAM back up**?
- Do backups have secure disposal policies after retention expires?

**Never delete records merely because an account was disabled.** Conversely, never keep personal data forever under vague "just in case" excuses: retention must follow organizational policies and legal obligations, minimizing unnecessary data.

### 14.3. Separating historical data from authentication paths

A lookup archive must never accidentally keep serving **authentication APIs, token issuance, or account edits** like the old system. Enforce least privilege, monitoring, query controls, and network/process isolation.

## 15. Parallel phase and the point of no return

### 15.1. Run in parallel to verify, not to keep two authorities indefinitely

A parallel phase helps compare outputs of the old and new systems:

- Reconcile identity/account mappings and target permissions.
- Compare JML events, provisioning results, access reviews.
- Measure login success rates, false access denials, and connector errors.
- Test role changes, Leavers, guests, and workloads.

However, **controlled parallel execution** differs from **uncontrolled dual writes**. Each target/attribute needs a primary writer; the other flow should be read-only/comparative or obey strict write-delegation rules.

### 15.2. Rollback does not mean unconditionally turning the old system back on

Re-enabling a legacy IdP post-cutover can:

- Reopen departed Leaver accounts.
- Restore old groups/roles conflicting with new access.
- Let clients fetch tokens from the old issuer.
- Corrupt audit history and connector states.
- Trigger update loops if both systems write.

Therefore, rollback plans need a **cutoff milestone**, conditions, owners, pre-switchback data reconciliation, and controls preventing **old permission replay**.

### 15.3. Point of no return

Identify the point after which direct rollback is unsafe or infeasible, e.g., after:

- Permanently deleting credentials/trusts with no approved recovery path.
- Stopping services and dismantling physical infrastructure.
- Migrating all records and changing schemas irreversibly.
- Executing JML changes on the new system that the old system cannot represent.

Beyond this point, the primary strategy is **fail-forward**: fix on the new system or recover components selectively from backup/DR—never arbitrarily reopen legacy flows.

## 16. Phased decommissioning process

A clear runbook defines **entry conditions, actions, owners, expected outcomes, verification methods, and failure exits**.

### Phase A – Discovery and classification

- Finalize lists of apps, sources, accounts, roles/groups, connectors, tokens, secrets, workloads, endpoints, and records.
- Confirm owners; ownerless components are routed for resolution, never skipped.
- Classify dependencies as **must-migrate / retire / archive / exception**.
- Prioritize high-impact authentication and privileged paths.

**Exit gate:** inventory covers full scope; high-risk dependencies have zero `"unknown"` statuses.

### Phase B – Handover and testing

- Verify JML, IdP/SSO, SCIM, and target applications.
- Migrate permissions, attribute sources, service accounts, logging/monitoring.
- Run positive and negative tests; verify rollback plan.
- Reconcile desired vs. actual for both users and workloads.

**Exit gate:** critical business dependencies migrated with execution evidence.

### Phase C – Quiesce the old system

- Stop accepting new requests or changes from migrated legacy flows.
- Drain or resolve remaining backlogs; avoid dropping JML events.
- Block the old system from writing to targets now owned by the new IAM.
- Restrict old admin privileges and save an approved config snapshot.

**Exit gate:** zero legacy write flows can re-grant policy-violating access.

### Phase D – Revoke trusts and access rights

- Remove SSO/OIDC/SAML trusts, LDAP clients, and connector credentials in approved order.
- Revoke or rotate secrets/API keys/PATs/SSH keys/certs.
- Deactivate legacy accounts/service principals and unneeded roles.
- Handle unexpired tokens/sessions per platform capability and policy.
- Monitor logs for requests hitting the old issuer/endpoints.

**Exit gate:** old auth/provisioning paths no longer work, save approved exceptions.

### Phase E – Archive, stop services, and dismantle infrastructure

- Export historical data and verify independent retrieval.
- Check backups, retention, integrity, and archive access permissions.
- Stop services/processes, endpoints, and network routes; update DNS/load balancers/firewalls.
- Decommission assets/infra and dispose of keys/certs/data per procedure.
- Update CMDB, service catalog, runbooks/helpdesk, and ownership.

**Exit gate:** old services stopped; data and evidence protected per policy.

### Phase F – Post-shutdown monitoring and project closure

- Monitor login/JML/connector errors, hits to old endpoints, and residual access.
- Reconcile on schedule; resolve exceptions and verify owner closures.
- Gather acceptance evidence, residual risk decisions, and operations handover sign-off.
- Terminate infrastructure and contracts/licenses only once zero valid dependencies remain.

**Exit gate:** acceptance criteria met and actual state verified.

## 17. Sample runbook for a system shutdown

The table below shows tasks in **dependency order**, not fixed durations. Actual ordering must match your organization's architecture and change windows.

| Step | Owner | Action | Pass criteria | If failed |
| --- | --- | --- | --- | --- |
| 1 | Change owner | Confirm go/no-go, scope, backups, on-call | Valid approvals | Postpone |
| 2 | IAM Ops | Capture account/role/trust state and backlog | Protected inventory/snapshot | Stop, supplement |
| 3 | IAM Ops | Block legacy writer, enable new connector per plan | Zero double-writes | Quiesce, reconcile |
| 4 | App owners | Test new login, refresh/renewal, roles, APIs | Critical cases pass | Halt cutover for failing app |
| 5 | Security/IAM | Test JML Joiner/Mover/Leaver and negative access | Zero non-compliant permissions | Remediate before proceeding |
| 6 | Platform | Revoke legacy tokens/secrets/trusts and check targets | Zero legacy access paths | Compensating blocks / escalate |
| 7 | Data owner | Verify archive/audit and retention | Independent retrieval, integrity | Do not delete source |
| 8 | Infra | Stop services/routes and dispose assets properly | Zero valid legacy connections | Analyze dependencies |
| 9 | SRE/IAM | Monitor errors, state drift, legacy requests | Zero blockers, alerts have owners | Incident/change rollback or fail-forward |
| 10 | Sponsor | Acceptance and handover | Complete evidence | Keep incomplete status |

Never apply `SUCCESS` as an overall status while a critical app lacks **readback** or a privileged secret remains unrevoked.

## 18. Mandatory tests before and after shutdown

### 18.1. Positive tests

- Active employees sign in via the new IdP into linked applications.
- Internal apps formerly on LDAP/Kerberos/RADIUS work on their replacement auth.
- Joiners get accounts with accurate attributes and permissions on the effective date.
- Movers receive new permissions **and lose old permissions**.
- Workloads with new identities call APIs within allowed scopes.
- Authorized emergency admin operations still have secure access during new-IdP outages (if required by business).
- New audit logs capture complete events and correlation IDs.

### 18.2. Negative tests

| Test | Expectation |
| --- | --- |
| Terminated account tries signing in via new IdP | Denied per policy |
| Leaver account tries retired legacy SSO/LDAP path | No valid auth path remains |
| API receives old-issuer token past acceptance window | Rejected |
| Service account uses revoked old secret | Fails authentication |
| Mover tries old permissions on SaaS | Denied by backend/API or target authz |
| User swaps resource ID to another tenant | Cannot read/edit out-of-scope data |
| Old connector tries using revoked provisioning API token | Zero write access |
| Direct admin role assigned outside desired state | Detected, alerted, or remediated per policy |
| Stale Mover event arrives after fresh Leaver | Does not reopen account/permissions |
| Target app fails to execute revoke | Workflow surfaces error, owner, retry, and alert |

Tests must execute in **authorized** environments/conditions without creating unauthorized access or disrupting real data. Use test accounts, narrowly scoped tokens, and test endpoints. Verify denials via responses/statuses and target evidence, not by attempting real data exfiltration.

### 18.3. Token lifecycle tests

Do not test only fresh logins. Inspect:

- Are sessions opened before cutover handled per policy?
- Can old clients' refresh tokens still refresh at the old issuer?
- How long do resource servers accept old access tokens?
- Have API JWKS/signing-key caches and issuer allowlists updated?
- When groups/roles are revoked, do APIs stop trusting stale claims promptly?

## 19. Responding when shutdown uncovers missed dependencies

No inventory is guaranteed 100% exhaustive. When shutdown breaks something, prioritize **mitigating impact without recklessly reopening old access**.

### Incident signs

- Login error rates spike across a group of applications.
- Automated jobs fail due to missing LDAP bind, client secret, or issuer.
- A legacy connector sends updates overwriting new accounts.
- Departed users can still access resources using old tokens.
- Applications cannot fetch token verification keys after old endpoints stop.
- Helpdesk cannot look up archived approval/revocation history.

### Response runbook

1. **Classify:** availability issue, wrong permissions, residual access, data/audit issue, or combined?
2. **Contain risk first:** for unauthorized access, restrict paths or revoke via an authoritative control source.
3. **Bound scope:** identify apps, principals, resources, timestamps, and impact level.
4. **Inspect source state:** HRIS/IGA, new IdP, SaaS/cloud, old issuer, and queues.
5. **Choose remediation:** fix new config, migrate missed dependency, controlled rollback within allowed window, or fail-forward.
6. **If reactivating an old component:** ensure latest Leavers/Movers are not reversed; block old connectors from writing bad access data.
7. **Verify:** re-test failure case and negative authorization; reconcile actual state.
8. **Log incident/audit:** root cause, remediation actions, owner, and control improvements.

Restarting a legacy IdP merely because an app threw errors can accidentally create an **access path no longer governed by JML**. Decisions require authorized approvers and emergency controls.

## 20. Measurement: When is legacy decommissioning successful?

Track metrics by **application group and risk tier**, not just totals:

| Metric | Meaning | How to avoid mismeasurement |
| --- | --- | --- |
| **Legacy authentication traffic** | How many valid requests still hit old issuer/LDAP? | Watch long enough windows, including rare jobs |
| **Legacy federation trust count** | Do any SPs/RPs/cloud roles still trust old issuer? | Check actual configs, not just project lists |
| **Legacy credential exposure** | How many secrets/tokens/keys remain active? | Reconcile with target systems/vault and owners |
| **Provisioning writer ownership** | Which targets still have dual writers or old connectors? | Inspect actual API tokens and running jobs |
| **JML event processing success** | Are Joiners/Movers/Leavers handled cleanly via new IAM? | Measure target outcomes, not event intake |
| **Mover residual entitlement** | Do old permissions linger after role changes? | Inspect effective access, including indirect rights |
| **Leaver revocation latency** | Time until each system actually blocks access | Never use send-command timestamp as enforced/verified |
| **Orphan account count** | Accounts lacking valid identity/owner | Include guests and NHIs |
| **Audit archive retrieval success** | Can history be queried without running old IAM? | Test real authorized data retrieval/restores |
| **Post-cutover incident rate** | Login/permission incidents post-shutdown | Separate wrong permissions from availability bugs |
| **Outstanding exception age** | How many unclosed dependencies exist and how old are they? | Every exception needs an owner and deadline |

SLO/SLA targets depend on business needs and sensitivity; no single figure applies universally.

### Avoid vanity metrics

`100% users migrated` does not prove **100% of old permissions were revoked**. `0 login errors` does not prove zero apps still trust the old issuer. You need both **valid business outcomes** and **proof that zero policy-violating legacy paths remain**.

## 21. Acceptance evidence and operational handover

A handover package should contain:

| Evidence | Minimum contents |
| --- | --- |
| **Final inventory version** | Apps, owners, accounts, connectors, trusts, NHIs, endpoints, exceptions |
| **Change approvals and timeline** | Cutover, quiesce, revoke, shutdown, and point-of-no-return milestones |
| **Mappings** | Identity/account IDs, role/group mappings, policy versions used |
| **JML test results** | Joiner/Mover/Leaver and negative cases |
| **AuthN/AuthZ test results** | SSO, LDAP/federation, old tokens, scopes/tenants, privileged paths |
| **Credential/trust revocation** | List of revoked/rotated items and verification outcomes |
| **Reconciliation report** | Desired vs. actual, remaining diffs, owners, and resolutions |
| **Data/archive evidence** | Retained records catalog, storage location, integrity, and retrieval test |
| **Monitoring handover** | Dashboards, alerts, runbooks, on-call, escalation criteria |
| **Risk acceptances** | Valid exceptions, acceptors, compensating controls, expiries |
| **Asset disposal record** | Infrastructure/services/licenses/CMDB disposed per procedure |

Example per-dependency decommission log:

```json
{
  "eventType": "iam.legacy-trust.revoked",
  "changeId": "iam-migration-010",
  "legacySystem": "idp-old",
  "targetSystem": "crm",
  "trustType": "saml-federation",
  "expectedState": "legacy-issuer-not-trusted",
  "result": "verified",
  "verifiedAt": "2026-11-23T09:30:00Z",
  "actor": "iam-operator",
  "approvalRef": "change-approved-871",
  "correlationId": "decom-wave-03"
}
```

Field names are examples. Logs should reflect **verified outcomes**, not mere intent. Never log plaintext secrets, private keys, passwords, or bearer tokens.

## 22. Responsibility assignment (RACI) and go/no-go authority

Decommissioning projects easily suffer responsibility gaps among IAM teams, app teams, and infrastructure.

| Task | Proposed Accountable / owner | Participating teams |
| --- | --- | --- |
| Lock scope and go/no-go decision | Authorized migration/change sponsor | IAM, Security, App owners, Ops |
| Verify identity sources and JML | IAM/IGA owner | HRIS, contract owners, service catalog |
| Migrate SSO/federation | Identity platform owner | App owners, Security |
| Migrate connectors/SCIM | IAM provisioning owner | SaaS/API owners |
| RBAC/ABAC and business access | Resource/data owners | IAM, Security, App owners |
| PAM/break-glass/privileges | Privileged access owner | Security, Cloud/Platform |
| Service accounts and secrets | Service/Platform owner | IAM, DevOps, Cloud |
| Archive/retention/audit | Data/Compliance owner | IAM, Security, Audit |
| Shutdown/asset disposal | Infrastructure/asset owner | IAM, Operations |
| Post-cutover monitoring | Operations owner | Helpdesk, Security, SRE |

This is a **reference assignment**; real RACIs must explicitly name Responsible, Accountable, Consulted, and Informed roles per organization. Never accept "done" from a team unless an owner is accountable for the application's end-state outcome.

## 23. Case study: retiring an old IdP across 120 applications

Suppose an organization has **120 applications** using diverse mechanisms: SAML SSO, OIDC, LDAP, and local accounts. This data is **hypothetical for instructional purposes**, describing no real system.

### Step 1: Inventory by dependency type

| Hypothetical group | Count | Priority risk |
| --- | ---: | --- |
| SAML/OIDC SSO | 70 | Old issuer/trust, tokens/sessions, and subject mapping |
| LDAP/Kerberos | 20 | Old bind accounts/endpoints, legacy jobs |
| SCIM-enabled SaaS | 15 | Duplicate writers, disable/group sync |
| Local-account apps | 10 | Deprovisioning and local permissions |
| Cloud/workload integrations | 5 | Service principals, credentials, federation trusts |
| **Total** | **120** | Requires per-app owner and evidence |

Hypothetical grouping does not preclude multiple dependencies in one app; real inventories may require many-to-many relationship tables rather than single-label classification.

### Step 2: Risk-tiered cutover waves

- **Wave 1 – low sensitivity:** validate SSO, logout, helpdesk, and readback processes.
- **Wave 2 – core business:** migrate SCIM/JML and account mappings.
- **Wave 3 – sensitive data/privileges:** rigorous AuthZ, SoD, token, PAM, and Leaver testing.
- **Wave 4 – hard legacy:** address LDAP, infrequent batch jobs, workload integrations, and exceptions.

Any wave failing its acceptance gate blocks cascading downstream retirement.

### Step 3: Uncovering hidden dependencies

Post-cutover, logs reveal a monthly reporting job still performing LDAP binds against the old directory. This is a **blocker for full shutdown**, even though 119 other apps migrated.

Appropriate plan:

1. Owner confirms job purpose and migration feasibility.
2. Implement new authentication; do not blindly copy old bind passwords elsewhere indefinitely.
3. Test the job on schedule or in authorized simulation.
4. Revoke old bind account/credentials and readback.
5. Update inventory and evidence.
6. Only then proceed with shutting down the old directory.

### Step 4: Leaver acceptance

Pick a terminated test identity: new IdP disabled, CRM inactive, cloud roles revoked—yet an old Git PAT remains valid. Decommissioning cannot be declared complete for this access path.

**Action:** revoke PAT, verify Git rejects the token, investigate why the inventory missed it, and update the new Leaver procedure.

### Scenario conclusion

"119/120 apps migrated successfully" helps track progress yet is insufficient for go/no-go. **One privileged LDAP dependency or one high-privilege stale token can leave residual risk unacceptable.**

## 24. Anti-patterns when decommissioning legacy IAM

| Anti-pattern | Consequence | Replace with |
| --- | --- | --- |
| **"New SSO works, shut off old IdP now"** | Misses federation, LDAP, sessions/tokens, rare jobs | Inventory and test both auth and downstream trusts |
| **Keeping two provisioning writers indefinitely** | Overwrites permissions; accounts reopen post-Leaver | Designate clear writer/authority and quiesce old writer |
| **Using email to match accounts** | Duplicates or misassigned identities | Stable IDs, namespaces, verified mappings |
| **Testing only login success** | Wrong AuthZ or residual access goes unseen | Test resource/tenant access and negative JML |
| **Deleting servers before checking audits** | Loses approval/revocation evidence | Archive with retrieval testing prior to shutdown |
| **Disabling connector without revoking credentials** | Old admin secrets stay active | Revoke/rotate and verify at target |
| **Ignoring in-flight tokens** | Resource servers still trust old issuer | Token/trust retirement at acceptance points |
| **Treating API responses as final state** | Misses partial errors and inherited rights | Readback/reconciliation, retries, and alerts |
| **Rolling back by reopening all old groups** | Re-grants revoked permissions | Rollback plan with state reconciliation |
| **Deleting service accounts by creator** | Breaks valid workloads | Assign service owners and migrate credentials safely |
| **Exceptions without expiration** | Legacy IAM lingers indefinitely unprotected | Owner, expiry, compensating controls, tracking |
| **Closing project without handing over alerts** | Drift/residual goes unhandled | Runbooks, on-call, acceptance, and ownership |

## 25. Checklist to decide whether the old system may be turned off

Evaluate by category; for unmet items, record owner, risk tier, and remediation conditions.

### Identities and lifecycle

- [ ] Authoritative sources defined for employees/contractors/workloads.
- [ ] Identity IDs and target account mappings stable, email-independent.
- [ ] Joiner, Mover, Leaver, and emergency suspensions run through the new system.
- [ ] Obsolete Mover rights revoked; Leaver access genuinely blocked.
- [ ] Zero untriaged old queues/backlogs remain.

### Authentication and access

- [ ] All SAML/OIDC relying parties and issuer trusts migrated or covered by valid exceptions.
- [ ] Legacy LDAP/Kerberos/RADIUS bind clients and old endpoints resolved.
- [ ] Sessions, refresh/access tokens, and JWKS/signing trusts assessed by actual lifetimes.
- [ ] RBAC/ABAC, group mappings, local app permissions, and SoD verified.
- [ ] PAM/JIT/break-glass paths work in the new system without opening out-of-policy access.

### Provisioning and non-human identities

- [ ] Only one writer is allowed to alter accounts/groups at each in-scope target.
- [ ] New SCIM/connectors tested for create/update/deactivate and readback.
- [ ] Old connectors/automations stopped writing; old admin tokens/secrets revoked.
- [ ] Service accounts, API keys, PATs, SSH keys, certificates, and cloud trusts have owners and resolution statuses.
- [ ] Critical workloads run post-cutover; old credentials revoked per policy.

### Data, operations, and auditing

- [ ] Historical data, approvals, access reviews, and audits archived and independently retrieval-tested.
- [ ] Backups and retention have owners, access controls, and proper disposal plans.
- [ ] Positive/negative tests and target permission states verified.
- [ ] Monitoring detects requests to legacy endpoints/trusts, provisioning errors, and residual access.
- [ ] Go/no-go, rollback/fail-forward, point of no return, and runbooks have approvers.
- [ ] CMDB, architecture diagrams, helpdesk, on-call, and operational owners updated.
- [ ] Any remaining exceptions have owners, expiries, compensating controls, and valid risk decisions.

### Remember

**Decommissioning a legacy IAM system is the final exam of a migration, not a power-off button.** You must prove the new system governs Joiner–Mover–Leaver, IdP/SSO, SCIM, RBAC/ABAC, service accounts, privileged access, and auditing—while old issuers, connectors, accounts, tokens, secrets, and trusts can no longer form policy-violating access paths. Only once dependencies are dismantled, required data is protected, and **actual state at target systems is verified** is decommissioning complete and residual access truly reduced.
