# Leaver flow — Revoking access when a user leaves an organization

> **Chapter:** Account lifecycle  
> **Topic:** Leaver flow  
> **Scope:** This lesson belongs to the SECURITY_AUTHENTICATION_FUNDAMENTALS module, covering identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery. This article focuses on the offboarding workflow when an employee, contractor, or user belonging to an organization leaves: identifying an authoritative event, disabling the account, revoking sessions and credentials, propagating changes to federated systems, preserving required data, and verifying that access has ended.

## 1. What is a leaver flow?

**Leaver flow** is the process of managing identities and access permissions when a person is no longer eligible to use an organization's resources. The triggering event may be an employee resigning, a contractor's contract ending, a student graduating, a partner ending collaboration, or a user's access being terminated by an authorized decision.

For example, An is an employee with accounts in an Identity Provider (IdP), email, VPN, source code platform, cloud console, and project management tools. When the final working day arrives, the organization must prevent An from starting new logins, revoke active sessions and tokens, remove memberships/roles, handle devices and credentials, and transfer ownership of work resources. If the organization only disables the account in the primary directory while access tokens, API keys, or sessions in other applications remain valid, An can continue accessing systems through those paths.

The leaver flow is part of the **account lifecycle**. It requires coordination across HR/contract management, IAM, the IdP, SaaS applications, infrastructure, device management, data owners, and incident response teams.

**Security objective:** after the approved effective time, all authentication and authorization paths within the revocation scope must be blocked within the defined SLA; resources requiring retention or handover must still be handled per policy with an audit trail.

### Learning outcomes

After this lesson, learners will be able to:

1. Distinguish the leaver flow from user-initiated account closure, suspension, and department transfers.
2. Identify authoritative offboarding event sources and effective times.
3. Build an inventory of related accounts, credentials, sessions, tokens, groups, devices, and workload identities.
4. Design the sequence of disabling, revoking, deprovisioning, and verifying outcomes.
5. Understand revocation limitations of JWTs, refresh tokens, session caches, and federation.
6. Handle SCIM, event propagation, retries, idempotency, and race conditions.
7. Preserve data, audits, legal holds, and asset handovers without maintaining the leaver's login access.
8. Build tests proving all access paths have been disabled within SLA.

## 2. Leaver differs from suspension, transfer, and account deletion

Not every personnel change calls for the same action.

| Event | Meaning | Common identity handling |
| --- | --- | --- |
| **Leaver** | User leaves the organization or authorized relationship ends | Disable sign-in, revoke access, and deprovision within scope. |
| **Suspension** | Temporarily pause access while the relationship may still exist | Temporarily lock, retain data and credential records per policy; recoverable after approval. |
| **Transfer** | Change group, unit, role, or tenant | Remove old permissions, grant new ones after checks; not by default an org-wide leaver. |
| **Leave of absence** | Extended leave or sabbatical | Apply dedicated policy; may reduce permissions or temporarily lock depending on risk. |
| **Account deletion** | Delete or anonymize account data per policy | Usually a separate step following retention, legal hold, and dependency checks. |
| **Rehire** | Former member returns | Re-verify relationship and grant permissions via a fresh workflow; never automatically reopen all old credentials. |

The leaver flow must not be reduced to "delete the user row." An account may be a foreign-key reference in audits, documents, transactions, and ownership records. Physical deletion too early can break audits or strip the system of the ability to determine who performed an action.

## 3. Event sources and decision authority

The leaver flow must start from an **authoritative data source**. For employees, the source is typically an HR Information System (HRIS) or approved HR workflow. For contractors, it may be a contract management system or an authorized sponsor. For students/partners, the source may be the corresponding relationship management system.

An event should contain:
- a stable user identifier, such as an internal employee/contractor ID;
- event type and relationship status;
- effective time;
- timestamp when the event was recorded;
- organization/tenant scope;
- issuing actor or system;
- request ID / approval reference;
- reason and urgency classification per policy.

Never identify the person to offboard solely by email or display name. Emails can change, be reassigned, or collide; use a stable key to map to the account and linked identities.

### Source verification and anti-spoofing

Never allow an arbitrary email or client request to trigger offboarding directly. Events require source authentication, issuer authorization checks, schema/version validation, correlation IDs, and anti-replay protection. Especially sensitive changes—such as emergency termination or temporarily retaining access during a transition—require policy-governed approval.

### Effective time

Distinguish:
- **Scheduled leaver:** known in advance, with a future effective time.
- **Immediate leaver:** access must terminate immediately upon approval.
- **Delayed/partial offboarding:** certain permissions are retained temporarily under an explicit decision, such as a read-only account for handover; must have an owner, scope, and expiry.

Do not infer the offboarding time from when the event was dispatched if the HR/contract source provides a separate effective time. Clocks, timezones, and late-arriving event handling must be explicitly specified.

## 4. Identity inventory prior to revocation

A person may hold multiple accounts and credentials beyond their primary account. Before terminating access, the system needs to know which identities and resources fall within scope.

An inventory may include:

- accounts in the primary directory/IdP and linked IdPs;
- local accounts in SaaS applications or legacy systems;
- federated identities by `issuer + subject`;
- session cookies, server-side sessions, and session versions;
- access tokens, refresh tokens, token families, and API tokens;
- passkey/WebAuthn credentials, security keys, OTP seeds, and recovery codes;
- client certificates, device certificates, SSH keys, and signing keys;
- groups, roles, tenant memberships, delegated permissions, and privileged roles;
- managed devices, device certificates, and remembered-device records;
- service accounts, workload identities, automation tokens, and secrets owned or managed by the person;
- ownership of repositories, cloud projects, mailboxes, calendars, tickets, documents, and data;
- physical access or non-IAM systems if within scope.

### Safe account linking

Use immutable subject/employee IDs and governed mappings to locate accounts. Never automatically revoke another user's account simply because emails look identical. For OIDC/SAML linked accounts, store `issuer + subject` or verified federation identifiers for accurate lookup.

The inventory may be incomplete if the organization lacks central IAM. In that case, per-application discovery, owner attestations, and periodic reconciliation are needed; never claim "all access revoked" while out-of-scope systems remain unverified.

## 5. Offboarding sequence and step objectives

A general sequence:

1. Verify the event, user, scope, and effective time.
2. Create an offboarding operation with a unique ID and write an audit entry.
3. Prevent new sign-ins by disabling the account/IdP principal or applying an equivalent blocking status.
4. Revoke active sessions, refresh tokens, and token families.
5. Remove groups, roles, tenant memberships, privileged grants, and delegated access.
6. Revoke personal credentials, certificates, SSH keys, and remembered-device bindings per policy.
7. Revoke or rotate secrets/workload credentials that the leaver owned or knew.
8. Deprovision downstream applications via SCIM/API/events or administrative workflows.
9. Handle devices, physical access, mailboxes, and work assets.
10. Verify outcomes across systems, handle errors, and track retries.
11. Retain audits, completion evidence, and approved exceptions.

In practice steps may run in parallel, provided invariants hold: the account cannot start new logins after the effective time; old sessions/tokens are invalidated within SLA; assets are not deleted before ownership/retention is handled; exceptions carry an owner and expiration.

~~~mermaid
flowchart TD
    A["Authoritative leaver event"] --> B["Validate identity, scope, approval, effective time"]
    B --> C["Create offboarding operation + audit"]
    C --> D["Disable sign-in at IdP / primary directory"]
    D --> E["Revoke sessions and refresh-token families"]
    E --> F["Remove roles, groups, memberships and grants"]
    F --> G["Revoke credentials, keys and certificates"]
    G --> H["Deprovision downstream apps and devices"]
    H --> I["Transfer ownership / preserve required data"]
    I --> J["Verify every system and retry failures"]
    J --> K["Close with evidence and approved exceptions"]
~~~

## 6. Disabling the account: blocking new sign-ins

Disabling an account or marking it inactive is an essential step to stop new authentication attempts. However, semantics vary by system:
- The IdP may reject new authentication while existing sessions persist.
- Local applications may cache account status.
- Some APIs verify JWT signatures locally without calling the IdP.
- Service accounts or API keys may not depend on the interactive user account.
- Linked accounts may exist in other tenants or IdPs.

Consequently, disabling in the primary directory is one layer of control, not proof that all offboarding is complete.

### Never rely on password rotation alone

Changing a password does not automatically revoke passkeys, OTPs, client certificates, API keys, refresh tokens, or already-issued sessions. The leaver flow must address every credential type and related authorization. For password-based accounts, the credential can be made unusable or rotated per policy, while still revoking all other access paths.

### Account state and audit

Keep explicit statuses such as `ACTIVE`, `SUSPENDED`, `DISABLED`, or `DEPROVISIONED` per the lifecycle model. Log actor, timestamp, reason, event source, and operation ID. Never delete the account record merely to prevent login; verifiers need to recognize the disabled status and deny access.

## 7. Revoking sessions and cookies

After an account is disabled, previously created sessions may remain active. You must:
- revoke individual server-side sessions or increment the account/session revocation epoch;
- invalidate caches across all instances and regions;
- revoke remembered-device/session bindings per policy;
- handle sessions in downstream applications;
- check account status or version close to authorization/commit points for sensitive actions.

Deleting cookies from the leaver's browser can rarely be guaranteed because the organization may no longer control the device or the browser may be offline. What is decisive is that the server rejects old session IDs. For distributed session stores, define propagation SLAs and fallback handling when cache invalidation fails.

## 8. Access tokens, refresh tokens, and revocation limits

Different token types behave differently:

| Credential/token | Offboarding handling |
| --- | --- |
| Opaque Access Token | Invoke authorization server revocation/introspection mechanisms; check resource server policy. |
| Self-contained JWT Access Token | Remains valid until `exp` if APIs do not check denylist, version, or introspection. Use short TTLs and revocation mechanisms for sensitive APIs. |
| Refresh Token | Revoke token or token family; prevent minting new Access Tokens. |
| API key/personal access token | Enumerate by owner, revoke, and check which automations use the secret. |
| ID Token | Not an API token; handle local sessions created from authentication and associated logout/revocation. |
| SAML assertion/authorization code | Typically short-lived and single-use; ensure replay cache/expiry, do not confuse with long-lived sessions. |

Never claim every JWT is revoked immediately if resource servers validate only signatures and `exp`. Shrink the exposure window using short-lived access tokens, introspection, account/session versions, denylists, or sender-constrained tokens depending on architecture.

Refresh tokens are especially critical: if left active, they can continue obtaining access tokens after the user leaves the organization. Token family rotation/reuse detection and revocation must execute at the authoritative authorization server.

## 9. Personal credentials: passkeys, MFA, and certificates

The leaver flow must invalidate credentials bound to the user or their devices in the respective registries.

### Passkeys/WebAuthn

- Disable/revoke the credential record or unlink it from the account per policy.
- Retain necessary metadata for audit; never store private keys.
- Account for discoverable credentials and synced passkeys under the RP's management model; revoke server-side bindings so new assertions are rejected.
- If a credential is shared across multiple accounts/services, determine revocation scope and notify owners.

### OTPs and recovery codes

- Invalidate old OTP seeds or authenticator bindings.
- Revoke recovery codes and backup methods.
- Do not rely solely on removing the app from the device; server-side verifiers must reject old codes/seeds.
- Revoke organization-managed phone/email recovery channels if policy requires.

### Client/device certificates

- Revoke certificates at the CA or registry per procedure.
- Update CRL/OCSP or equivalent revocation status used by verifiers.
- Remove certificate mappings to accounts, devices, or workloads.
- Handle private keys on organization-managed devices via MDM/wipe when permitted.
- Do not wait for natural expiration when immediate blocking is required.

### SSH and signing keys

- Remove public keys from authorized key inventories or access management systems.
- Revoke certificates/SSH CA principals when using certificate-based SSH.
- Rotate signing keys/shared secrets known to or controlled by the leaver.
- Check whether keys were copied into CI/CD, other laptops, repository secrets, or vault policies.

## 10. Removing groups, roles, and delegated access

A disabled account can still leave behind permissions or grants in systems that do not check IdP status on every request.

Review:
- direct group memberships and inherited memberships;
- role assignments across tenants, projects, subscriptions, and applications;
- admin/privileged roles and elevation grants;
- OAuth consents and delegated grants;
- shared mailboxes, calendars, file shares, and service ownership;
- VPN/network access, database grants, and cloud IAM;
- external collaborations, guest accounts, and partner organizations;
- break-glass or emergency access assignments.

Role mappings must be verified at both the IdP and resource applications. Removing a group at the IdP does not guarantee the app updated if SCIM/event sync failed or the app caches group claims in stale sessions/tokens.

### Least privilege and temporary access

If read-only access must remain for handover, create a separate grant with explicit scope, owner, approval, and expiration. Never keep the leaver's personal account active simply so someone else can use it. Never share the departed person's password or passkey.

## 11. SCIM and downstream deprovisioning

SCIM helps synchronize lifecycle state from an identity system to SaaS/apps. In SCIM 2.0, a user can be deactivated by updating the `active` attribute to `false`; exact resource deletion handling and semantics depend on the service provider and integration contract.

A downstream flow:
1. Provisioning service receives an authenticated leaver event.
2. Maps the immutable subject to the target app's SCIM user ID.
3. Sends `PATCH`/deactivation per the configured schema and capabilities.
4. Verifies the response and post-update resource status if needed.
5. Records per-app results; retries transient failures.
6. Alerts when an app lacks automated deprovisioning or fails to respond.

Never assume every SaaS fully supports SCIM. Some apps require custom APIs, tickets, or admin actions. The inventory must document owners and verification procedures.

### Retries and idempotency

Deprovision events may be delivered multiple times. Consumers must be idempotent: receiving the same operation again must not corrupt state or trigger duplicate side effects. Use event IDs/versions, store per-target-application status, and retry with backoff. Never silently drop permanent errors; route them to a dead-letter/exception queue and open remediation tasks.

## 12. Race conditions and residual access windows

In distributed systems, offboarding events do not reach all services simultaneously. Scenarios include:
- the user starts a new login between HR event creation and IdP disablement;
- a session verified prior to disablement commits a request afterward;
- a JWT remains valid at an API that does not perform introspection;
- a SCIM event arrives late or is lost;
- role/membership caches are not invalidated yet;
- background workers execute using the leaver's tokens or secrets.

Countermeasures:
- define effective times and propagation deadlines by risk level;
- disable primary sign-in early per policy;
- use event versions and outbox patterns so post-commit events are not lost;
- retry and reconcile against inventory;
- check account/session version close to commit for sensitive actions;
- shorten TTLs on credentials with limited revocation mechanisms;
- prioritize synchronous revocation for privileged accounts or urgent incidents;
- track every target that has not yet confirmed completion.

~~~text
T0: HRIS records leaver event with effectiveAt
T1: IAM receives and authenticates event
T2: Primary IdP disables account
T3: Session/token revocations are published
T4: SaaS A receives SCIM deactivation
T5: SaaS B times out, retaining stale permissions
T6: Retry/reconciliation detects SaaS B is not yet deprovisioned
T7: Owner handles exception and verifies state
~~~

Never equate "event emitted" with "all systems revoked." Track per-target status such as `PENDING`, `SUCCEEDED`, `RETRYING`, `FAILED`, or `MANUAL_REVIEW`.

## 13. Privileged users and emergency leavers

Admin accounts, cloud operators, security engineers, or staff with sensitive data access require priority handling. If there is a risk of insider threat or credential compromise, the organization may need immediate revocation upon decision approval.

Priorities:
- disable interactive login at the IdP/directory;
- revoke privileged sessions and refresh tokens;
- revoke elevation/PIM grants, VPN, and remote access;
- revoke admin API keys, SSH/certificates, and cloud roles;
- rotate shared secrets known to that person;
- lock/revoke device certificates and handle devices per policy;
- monitor activity after the effective time;
- preserve audits and evidence per incident/legal procedures.

Never use a leaver's personal account as break-glass access. Emergency access must be a dedicated identity with its own owner, independent controls, MFA, and audit trail.

## 14. Service accounts, workload identities, and secret ownership

Employees may create or manage credentials used by automation. An individual's offboarding should not break production workloads, nor should secrets known to that person remain open access paths.

Review:
- service accounts created or owned by the person;
- API keys/personal access tokens embedded in CI/CD;
- cloud access keys and workload federations;
- SSH deploy keys, signing keys, and package registry tokens;
- database credentials, webhook secrets, and integration secrets;
- vault policies, secret rotation ownership, and approval groups;
- scheduled jobs, bots, and automations using personal credentials.

Never automatically delete a service account solely because its creator departed. Transfer ownership to an authorized team/service owner, verify dependencies, rotate secrets the leaver could know or control, and test the workload. Avoid transferring an individual's personal password or private key to another person.

## 15. Devices, assets, and physical access

IAM offboarding often coordinates with endpoint/device management and physical security:
- revoke device certificates and MDM enrollment where appropriate;
- lock or wipe organization-owned devices per policy, legal hold, and management capabilities;
- revoke VPN profiles, Wi-Fi certificates, and remote access;
- revoke badges, access cards, physical keys, or lab access;
- handle personal devices (BYOD) per agreements and legal boundaries;
- reclaim organization-managed SIMs/phone numbers if used for MFA;
- check data and credential copies in backups/endpoints.

Never assume wiping a personal device is always permitted. Distinguish company-owned, BYOD, and shared devices; actions need clear justification, an owner, and an audit trail.

## 16. Asset handover and data preservation

A leaver's account may own assets that must remain operational:
- repositories, pull requests, and packages;
- cloud projects, subscriptions, and infrastructure;
- mailboxes, calendars, and documents;
- tickets, incidents, dashboards, and alerts;
- databases/schemas, secret vaults, and service integrations;
- contracts, records, and customer data.

Before deleting or archiving an account, designate a new owner and transfer assets per policy. Transferring ownership never means sharing personal credentials. For instance, a mailbox can be delegated or archived; the replacement should never sign in with the former employee's password.

### Retention and legal hold

Distinguish business data to retain, audit logs to preserve, credentials to revoke, and personal data to delete under retention policy. Legal hold may require preserving specific data; it is never a reason to keep the leaver's login access active. Restrict access to retained data to authorized personnel.

## 17. Rehire and account recovery after offboarding

If a former leaver returns, do not automatically reactivate all old credentials. You must:
1. Receive a rehire event from an authoritative source.
2. Verify identity and the new relationship.
3. Determine whether the old account may be reused per policy or a new account must be created.
4. Check whether email/username has been reassigned or changed.
5. Issue fresh credentials and devices through enrollment workflows.
6. Re-verify memberships, tenants, roles, and manager.
7. Never restore revoked sessions, refresh tokens, or credentials.
8. Audit the link between old and new records.

Account recovery must never be used to bypass offboarding. Users must prove control over their identity per policy before receiving new credentials.

## 18. Privacy, separation of duties, and notifications

Leaver events carry sensitive HR details. Share only the minimum data needed by each system:
- IAM needs identifier, effective time, scope, and approval reference;
- app owners need the accounts/resources to deprovision;
- endpoint teams need device inventory;
- legal/compliance needs data within their authorized scope.

Never broadcast termination reasons or sensitive personal data to every application when they only need active/inactive status.

Separation of duties:
- HR/contract owner confirms the relationship and effective time;
- IAM executes identity disablement/revocation;
- application owners handle app-specific permissions;
- data owners take over assets;
- security/audit reviews exceptions and completion evidence.

For sensitive cases, notify managers and the leaver at the approved time. Do not let premature alerts undermine security procedures, nor withhold information beyond legitimate needs.

## 19. Auditing and completion evidence

A leaver workflow should have a unique operation ID and per-target-system outcomes.

Audits can record:
- internal subject/employee ID;
- event source and event ID/version;
- effective time and received time;
- actor/approval reference;
- accounts/tenants/services processed;
- timestamps for disablement, session revocation, token revocation, and deprovisioning;
- references of revoked credentials/devices;
- per-target results and retry counts;
- resource ownership transfers;
- approved exceptions, owners, and expirations;
- verification evidence and verifier identity.

Never log passwords, raw tokens, private keys, recovery codes, or secrets. Protect audits with least-privilege access, integrity controls, and appropriate retention.

### Completion is not an ambiguous boolean

Define explicit stages:
- **Identity disabled:** IdP/primary account rejects new logins.
- **Sessions revoked:** active sessions are rejected.
- **Credentials revoked:** in-scope credentials are invalidated.
- **Entitlements removed:** roles/groups/grants removed.
- **Downstream deprovisioned:** all target apps confirmed or covered by exceptions.
- **Assets transferred/preserved:** ownership and retention addressed.
- **Verified complete:** all mandatory requirements completed or exceptions hold approval, owner, scope, and expiry.

If a SaaS app fails to respond, the workflow must not report "fully complete" without confirmation evidence or an approved exception.

## 20. Pseudocode orchestrating a leaver event

Illustrative Java example:

~~~java
OffboardingResult processLeaverEvent(VerifiedLeaverEvent event) {
    eventVerifier.requireTrustedSource(event);
    eventVerifier.requireValidSchemaAndSignature(event);
    eventVerifier.requireFreshOrKnownDuplicate(event);

    PersonRecord person =
        personRepository.requireByImmutableSubject(event.subjectId());

    OffboardingOperation operation =
        operationStore.createOrGetIdempotently(
            event.eventId(), person.id(), event.effectiveAt());

    if (operation.isCompleted()) {
        return operation.savedResult();
    }

    // Block new sign-ins before processing downstream targets.
    identityService.disableInteractiveSignIn(
        person.id(), operation.id());

    sessionService.revokeAllSessions(person.id(), operation.id());
    tokenService.revokeRefreshTokenFamilies(person.id(), operation.id());

    entitlementService.removeOrganizationGrants(
        person.id(), operation.id());

    credentialService.revokeUserCredentials(
        person.id(), operation.id());

    // Each target tracks its own status, retries, and audit trail.
    for (ApplicationTarget target : inventory.targetsFor(person.id())) {
        targetDeprovisioner.enqueueIdempotently(
            target, person.id(), operation.id());
    }

    assetService.createOwnershipTransferTasks(person.id(), operation.id());
    return operationStore.summarizeCurrentStatus(operation.id());
}
~~~

This is conceptual pseudocode. Production implementations need to:
- verify event signatures/transport identity and approvals;
- distinguish scheduled events from immediate events;
- avoid executing steps prior to effective time unless policy permits;
- use transactions/outbox so tasks are not lost after disabling the account;
- process each target independently with retry/backoff/dead-letter handling;
- ensure revoke/deprovision operations are idempotent;
- avoid running unbounded synchronous loops on request paths;
- check account and target inventory before marking complete;
- define rollback/compensation for erroneous or canceled events without automatically re-enabling revoked credentials.

## 21. Testing the leaver flow

| Test case | Expected outcome |
| --- | --- |
| Valid leaver event, current effective time | Create operation and disable account per policy. |
| Event missing immutable subject ID | Reject or route to manual review; never infer from email. |
| Untrusted event signature/source | Reject and audit. |
| Replayed event with same ID | Handle idempotently without wrongful side effects. |
| Future scheduled leaver | Schedule for effective time, do not disable prematurely outside policy. |
| Immediate leaver | Prioritize disabling sign-in and revocation per urgent SLA. |
| Account exists across multiple IdPs/tenants | Inventory and process within the exact approved scope. |
| Matching email but different immutable subject | Do not mistakenly revoke the wrong account. |
| Old session cookie replayed after revocation | All relevant verifiers reject. |
| Unexpired JWT after leaver | APIs apply defined TTL/introspection/version policy; residual risk documented. |
| Active refresh token | Token family revoked; no new Access Token issued. |
| Passkey assertion after credential revocation | RP rejects credential. |
| Old OTP/recovery code | Verifier rejects. |
| Revoked client certificate | Verifiers observe revocation status within SLA. |
| Personal SSH key / API key | Removed/revoked from corresponding inventory. |
| Inherited groups/roles | Effective permissions removed, not just direct membership. |
| SCIM target timeout | Target remains retrying/failed, not marked complete. |
| Duplicate SCIM event | Deprovisioning is idempotent. |
| Lost cache invalidation | Authoritative status source still blocks session within SLA. |
| In-flight request during revocation | Sensitive actions check status close to commit. |
| Service account owned by leaver | Transfer owner and rotate secrets per dependencies; workload tested. |
| BYOD device | Wipe/retire only per verified policy and authority. |
| Repository/mailbox needing handover | Ownership transferred; audits and data preserved. |
| Active legal hold | Required data retained while login remains blocked. |
| Rehire | Fresh credentials enrolled; old sessions/tokens not restored. |
| Downstream app outside inventory | Do not declare complete until discovered/owner-verified. |
| Retry after partial failure | Resume from incomplete targets without duplicating committed side effects. |
| Audit review | Records event, actor, target, time, status, and exceptions; zero secrets. |

## 22. Case study exercise

An engineer leaves the company at the end of the day. The HRIS sends the event 20 minutes after the effective time. The IdP disables the account, but several APIs only validate JWTs with an 8-hour lifetime. One SaaS app misses the SCIM event due to a network error. The engineer owns repositories, cloud projects, and CI/CD secrets. The account record is deleted immediately after IdP disablement, leaving operations without the mapping needed to trace tokens and resources.

**Analysis tasks:**

1. Which points in this leaver flow create residual access windows?
2. How should event/effective time and propagation SLAs be designed?
3. How must unexpired JWTs and refresh tokens be handled?
4. How should SCIM retries avoid duplicate deprovisioning or missed targets?
5. Which secrets/workload credentials need inventory and rotation?
6. How should ownership of repositories/cloud/CI be transferred without sharing personal credentials?
7. Why should the account record not be deleted immediately after disablement?
8. What criteria allow the workflow to report completion?

**Analysis guidance:** HRIS events need source authentication, immutable subjects, event IDs, and effective times; detect late events and trigger urgent remediation per policy. Disabling at the IdP blocks new logins without invalidating self-contained JWTs; use appropriate TTL/introspection/version/denylist controls and revoke refresh token families. SCIM targets require retries, dead-letter queues, and manual owners while maintaining per-app state. Inventory keys, deploy tokens, cloud roles, vault secrets, and service accounts; transfer ownership, rotate secrets known to the leaver, and test workloads. Keep account/audit mappings per retention rather than physically deleting prior to resolving dependencies. Report complete only when all mandatory targets are verified or exceptions carry approval, owner, and expiry.

## 23. Review checklist

- [ ] Leaver events originate from an authoritative source, authenticated and appropriately approved.
- [ ] Identifiers use immutable subject/employee IDs, not email alone.
- [ ] Effective time, timezone, urgency, and scope are explicitly defined.
- [ ] Inventory covers accounts, IdPs, sessions, tokens, credentials, roles, devices, and workload identities.
- [ ] Primary sign-in is disabled within SLA.
- [ ] Sessions and refresh token families are revoked.
- [ ] JWT/resource server revocation limitations are explicitly addressed.
- [ ] Passkeys, OTPs, recovery codes, certificates, SSH keys, and API tokens are reviewed.
- [ ] Groups, roles, delegated grants, and tenant memberships are removed.
- [ ] Downstream SCIM/APIs track per-target status, retries, idempotency, and dead-letter queues.
- [ ] Caches/replicas and in-flight requests have race/consistency policies.
- [ ] Service account/workload secrets transfer ownership and rotate when needed.
- [ ] Corporate devices, BYOD, and physical access are handled per policy.
- [ ] Resource ownership is transferred prior to archiving/deletion.
- [ ] Legal hold and retention are respected; retained data does not preserve login access.
- [ ] Rehires do not blindly restore revoked credentials/sessions.
- [ ] Audits log event, actor, target, outcome, and exceptions without storing secrets.
- [ ] "Completed" requires per-target evidence or approved exceptions.
- [ ] Tests cover event replay, delayed events, partial failures, token TTLs, races, and retries.

## 24. Takeaways

**The leaver flow is the process of revoking all access rights tied to a terminated relationship, not merely disabling one directory account.** It must start from an authoritative event and stable identifier, block new sign-ins, revoke sessions/tokens/credentials, remove permissions, deprovision downstream apps, address devices and workload secrets, and verify each system. Data and assets are retained or handed over per retention/legal policy; account records are never deleted before audits and dependencies are resolved.

When reviewing, ask: **Who is authorized to emit a leaver event and what is its effective time? Can all of that person's accounts/credentials/tokens be located? Which paths remain usable for JWTs and refresh tokens? Who monitors and retries failed SCIM or cache updates? Do service accounts and secrets have new owners? How are assets handed over? Is there evidence confirming every mandatory target has denied access?**
