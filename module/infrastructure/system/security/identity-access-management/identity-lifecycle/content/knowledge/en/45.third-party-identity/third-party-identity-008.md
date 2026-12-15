# Partner Offboarding: Terminating Partner Access in IAM

## 1. What is partner offboarding?

**Partner offboarding** is the process of **ending or narrowing an access relationship between an organization and an external partner in a controlled manner**, while revoking identities, permissions, sessions, credentials, and integrations that no longer have a valid basis. A partner may be a reseller, co-delivery business, distributor, consulting firm, supplier, or an organization co-operating a B2B platform.

Unlike deleting a single account, partner offboarding must answer simultaneously:

1. **Which relationship is ending?** One contract, project, tenant, service, or the entire partner?
2. **Which principals are affected?** External users, guest accounts, groups, service accounts, OAuth clients, workload federations, or technical accounts?
3. **Which permissions must lose effect?** Roles, memberships, API scopes, access grants, document shares, PAM privileges, network rights, and direct ACLs?
4. **When must access stop?** Immediately upon a risk event, at contract expiration, or after an approved transition step?
5. **How is it verified?** Have target systems actually blocked old and new requests, or is there only a pending ticket?
6. **What is retained?** Data, logs, evidence, backups, or contract records under legal obligations and retention policies?

Example: Company A grants partner B access to its order system for product distribution. B has 20 SSO employees, three support guest accounts, two API clients syncing orders, and one maintenance technical account. When the A–B contract ends, **locking the 20 employees at B's IdP is insufficient**. A must block new logins, deactivate contract-dependent grants, handle active sessions/tokens, turn off machine integrations, remove permissions on target apps, and verify B can no longer read or alter A's data outside separately approved scopes.

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, this is the organization-level **Leaver** scenario of **Joiner–Mover–Leaver (JML)**. It ties closely to **IdP, SSO, SCIM, RBAC/ABAC, service accounts, PAM, auditing**, and the goal of reducing **residual access**.

### Learning outcomes

Learners can:

- Distinguish offboarding a principal from offboarding a collaboration relationship;
- Inventory affected principals, resources, and permissions;
- Design mechanisms to block new provisioning before removing old permissions;
- Revoke users, workloads, sessions, tokens, app permissions, and federation configs in the right order;
- Handle cases where one partner has multiple contracts or multiple tenants;
- Reconcile and record completion evidence, including technical/legal exceptions;
- Build runbooks, KPIs, and tests preventing permission reactivation.

## 2. Do not equate user offboarding with partner offboarding

One partner may operate across multiple concurrent relationships. One B employee resigning does not mean all of B must be locked. Conversely, completely terminating the A–B relationship may require revoking many identities beyond the employee roster.

| Offboarding level | Illustrative event | Revocation scope | Scope to keep |
|---|---|---|---|
| One **grant** | U no longer needs to read project P42 | U's read permission on P42 | U's other valid permissions |
| One **membership** | U leaves `tenant-B` | All grants dependent on `tenant-B` membership | Valid memberships in other tenants if any |
| One **principal** | Engineer B resigns | That individual's guest, sessions, and grants | Other B employees |
| One **workload** | Integration API W retires | Client W, credentials, scopes, and related webhooks | Other permitted B clients |
| One **relationship/contract** | Distribution contract P42 expires | All grants dependent on P42 contract | Active support contract P51 |
| One **partner organization** | A ends collaboration with B completely | All relationships, users/workloads, and trust serving only B | Independent partner C's access |

**Principle:** Revoke by **permission provenance** and **relationship scope**, not by a guessed email list from a domain. One IdP or email domain can serve multiple partners, subsidiaries, or relationships. If a trust configuration is shared, never delete it blindly and disrupt remaining valid relationships.

### Three states to track independently

- **Partner/relationship state:** is the organization, contract, or project active, suspended, or terminated?
- **Principal state:** is the user/guest/workload active, suspended, or revoked?
- **Entitlement/session state:** which grants, roles, tokens, and sessions actually retain access?

A principal may stay active because they still use another contract, yet **grants originating from the ended contract must be DENIED**. An unexpired token does not make an ended contract or grant valid again.

## 3. Triggers for partner offboarding

### 3.1. Planned offboarding

| Trigger | Signal source | Handling |
|---|---|---|
| Contract expires, not renewed | Contract/procurement | Lock down access cutoff date, scope, resource owners, handover |
| Project completes early | Sponsor/project owner | Revoke project permissions, keep other contracts if any |
| Partner switches to new provider | Business owner/vendor management | Prepare transition plan, remove old permissions at cutover |
| Collaboration model shifts | Partner manager, legal | Re-evaluate relationship, grants, IdP trust, and owners |
| Retire an API integration | API owner/technical owner | Disable dedicated client and credentials, verify API |
| Restructuring or tenant change | Partner admin, IAM | Verify new org, migrate controllably, never accumulate permissions |

### 3.2. Emergency offboarding

Immediate locking may be required upon detecting partner compromise, leaked keys, access policy violations, severe data risks, or suspended relationships. Here, **priority shifts to containment**: deny new requests, block sensitive privileges and credentials, handle open sessions, then investigate scope and complete reconciliation. Never wait for every data-handover formality before stopping active dangerous access.

### 3.3. Input events must be trustworthy

An email claiming "partner terminates contract" could be mistaken or spoofed. Workflows must verify events via contract systems, sponsors, registered partner contacts, or authorized verified channels. In emergencies, policy may allow security teams to issue a time-bounded suspension prior to full verification, provided logs, scope, and an accountable owner exist.

Every event needs a relationship identifier, source, effective timestamp, priority, approver, and correlation ID. Never use display names or emails as the sole key to trace all permissions.

## 4. Mapping dependencies before revocation

### 4.1. Checklist of access layers to discover

| Layer | Objects to list | Possible data sources |
|---|---|---|
| B2B relationship | Partner ID, contract, sponsor, project, tenant | Partner/contract registry |
| Humans | External users, guests, aliases, groups, memberships | IAM, IdP, guest directory |
| Authentication | OIDC issuer, SAML IdP trust, broker mappings | Federation configuration |
| Provisioning | SCIM clients, group mappings, JIT rules, invitations | Provisioning/IAM |
| Authorization | RBAC roles, ABAC grants, delegated admins, app ACLs | Policy/grant store and applications |
| Remote access | VPN/ZTNA, SSH, jump hosts, remote-support access | Network/PAM platform |
| Privileges | PAM vault checkouts, JIT elevations, privileged sessions | PAM/audit |
| Workloads | OAuth clients, API keys, service accounts, mTLS certificates | AS, API gateway, IAM, secret inventory |
| Developer tooling | Repositories, CI/CD, deployment roles, artifact registries | Git/DevOps platform |
| Data | Shared folders, external links, database roles, BI dashboards | Data owners/SaaS |
| Background integrations | Webhooks, queue consumers, scheduled jobs, cloud trusts | Integration/cloud platform |
| Sessions/tokens | App sessions, refresh tokens, access tokens, key material | IdP, AS, resource servers |

**Target-app permissions may diverge from central IAM.** An admin may have shared a file directly with B's employee or manually created an API key months earlier; these must be uncovered through inventory and reconciliation.

### 4.2. Traceable dependency model

~~~mermaid
flowchart TD
    B["Partner B"] --> R1["Relationship CTR-P42"]
    B --> R2["Relationship CTR-P51"]
    R1 --> G1["P42 user group grant"]
    R1 --> C1["OAuth client W"]
    R1 --> A1["Data share / ACL"]
    G1 --> U1["Guest U"]
    G1 --> U2["Guest V"]
    U1 --> S1["App / PAM session"]
    C1 --> K1["Secret / certificate"]
    C1 --> Q1["API / webhook"]
    R2 --> G2["Project P51 grant"]
    G2 --> U3["Guest X"]
~~~

If only CTR-P42 ends, the system must locate G1, C1, A1, and their dependents; **do not auto-delete G2 or U3's account under CTR-P51**. If all of B ends, scope expands to both R1 and R2.

### 4.3. Designing identity and permission keys

You should have:

- Stable Partner ID and relationship/contract ID;
- Local principal ID, human/workload type, and authentication source;
- Grant ID, role, tenant/project/resource/action, expiry, owner, and originating relationship;
- Links to target systems/credentials;
- Desired and actual states at inspection time.

With OIDC, link users via the verified **(issuer, subject) pair**; with SAML, use a stable identifier bound to a trusted issuer/IdP. With workloads, use client/workload identities bound to authorization server and owner. Never treat matching emails as evidence to revoke a different person or transfer permissions to someone new.

### 4.4. What if inventory is incomplete?

Explicitly note systems lacking permission-export APIs, groups checked only manually, and permissions that may remain undiscovered. **Never close offboarding as `verified` while critical targets remain unverified**. Depending on risk, block access at the gateway/network layer as a temporary control, while still resolving root permissions and reporting exceptions.

## 5. Responsibilities, approvals, and control gates

| Role | Primary offboarding responsibility |
|---|---|
| Business sponsor | Confirm relationship/work ended, remaining needs gone, cutover deadline |
| Partner/vendor manager | Confirm contract, legal entity, contacts, and partner notification |
| Resource owner | Approve revocation scope and handling of owned resources/data |
| IAM / Identity governance | Identify related rights, block new issuance, revoke, preserve trails, reconcile |
| Security / Incident response | Direct containment, emergency priorities, handle privileges and incidents |
| App owner | Remove grants/ACLs at target apps and provide `verified` results |
| API/platform/DevOps owner | Disable workloads, clients, keys, CI/CD, cloud trusts, and webhooks |
| Legal/privacy/data owner | Decide data retain/delete/transfer obligations per contract and regulation |
| Contact at B | Confirm principal roster, assist handover, report partner-side changes |

A sponsor cannot substitute for a resource owner to self-approve every technical operation; conversely, IAM should not decide unilaterally that data must be deleted immediately when a contract ends. Separate business decisions, authorization, and data obligations clearly.

### 5.1. Pre-offboarding checklist

Before the planned access cutoff date, have:

1. Organizational/relationship scope and affected systems;
2. List of owners, contacts, and approvers;
3. Cutover timestamp with explicit timezone, SLA deadline, and priority;
4. Inventory of users, groups, clients, secrets, sessions, grants, shares, and machine accounts;
5. Mechanisms blocking provisioning from reactivating permissions;
6. Target-app execution plan, confirmation criteria, and error handling;
7. Data/deliverable handover plan, record retention, and exceptions;
8. Verification method via actual requests, not database status flags alone.

### 5.2. Avoid deleting needed evidence too early

Deleting guest records or IdP mappings right at the start can sever the link needed to find leftover grants. Usually you should **suspend access and capture inventory first**, then revoke permissions, reconcile, and finally consider deletion/anonymization per retention policy. Incident scenarios may demand faster isolation while still protecting audit trails.

## 6. Step 1: close new permission-issuance paths

This step is frequently missed: IAM revoked old grants, yet **JIT login, SCIM sync, invitations, or a running provisioning job** recreates records or permissions from a still-active relationship config.

### 6.1. Enforce relationship state

When a contract/relationship expires or is suspended, policy must deny **any new grant request depending on that relationship**. This can be modeled via `terminated`/`suspended` statuses or explicit eligibility flags checked by policy. Determine whether **blocking new issuance** occurs simultaneously with **blocking all existing access**; emergency offboarding prioritizes stopping active use immediately.

Logic example:

~~~text
mayProvision(principal, grantRequest):
    if principal.identityStatus != "active": DENY
    relationship = findRelationship(grantRequest.relationshipId)
    if relationship.status != "active": DENY
    if now >= relationship.expiresAt: DENY
    if not approvedSponsorAndResourceOwner(grantRequest): DENY
    if not withinAllowedPartnerScope(principal, grantRequest): DENY
    ALLOW
~~~

Pseudocode is illustrative only. Policies must be enforced across **all relevant permission-creation paths**, not just the guest invite UI: SCIM, JIT, admin scripts, delegated administration APIs, CSV imports, or automated role assignments.

### 6.2. Block reverse provisioning loops

A SCIM source on B's side may keep pushing users/groups to A even after A marked the relationship terminated. If A only deletes users without fixing policy/mappings, records can reappear. Remedies:

- Mark the provisioning source and linked objects ineligible;
- Stop or scope mappings tied to the ended relationship;
- Process `deactivate`/`remove group` events and late-arriving data idempotently;
- Block `add user` or `add group` operations from reactivating revoked grants;
- Log **refused provisioning** outcomes to detect integrations not yet stopped;
- Coordinate with partner B to close the SCIM connection once all shared permitted scopes end.

A **shared SCIM client** may serve multiple partners or contracts; never revoke indiscriminately if doing so breaks other valid flows. When a shared connector cannot be stopped outright, apply relationship-based policy and data-scope filtering.

### 6.3. Delegated admin

If B was allowed to invite staff or manage groups inside `tenant-B`, block the corresponding **delegated administration** when the relationship is no longer active. Blocking user login while forgetting admin API rights or another admin user could allow B to re-create accounts.

## 7. Step 2: revoke human identities and resource permissions

### 7.1. Human principals: guests, external users, and federated users

Human identities may be represented by local guests in A's IdP, accounts in SaaS apps, or local principals linked to B's IdP via OIDC/SAML. Offboarding must locate **all corresponding records** and grants originating from the ended relationship.

Operations typically include:

1. Disable local guests/principals if zero other valid permissions remain;
2. If the principal retains permissions under another relationship, revoke only memberships/grants from the ended relationship;
3. Remove contract-dependent group/role/resource assignments;
4. Revoke unredeemed invitations and prevent old invitations from creating new rights;
5. Strip delegated admin or elevated roles;
6. Address SaaS, repo, project, database, cloud console, VPN/ZTNA access, and direct shares;
7. Reconcile all results, including systems not federated with IAM.

Do not equate **disabling a user** with **deleting an account**. Disabling blocks many login forms yet does not always handle groups, sessions, tokens, or direct shares; deleting can harm audit history and does not prove permissions in other systems were revoked.

### 7.2. Revoke by provenance (grant provenance)

Suppose B employee U holds:

- read grant on project P42 from contract CTR-P42;
- comment grant on P51 from contract CTR-P51;
- a document share manually created by the app owner.

When CTR-P42 ends, IAM must remove the P42 grant and all P42-dependent extras; the P51 grant stays only if P51's contract, sponsor, and resource owner remain confirmed. Manual shares must be triaged: revoke if serving P42; review if provenance is unclear rather than blindly skipping.

### 7.3. Do not forget sessions and tokens

**IdP sessions**, **app sessions**, **refresh tokens**, and **access tokens** have separate lifecycles:

| Object | Can stay active after source disable? | Relevant countermeasure |
|---|---|---|
| B's IdP session | Depends on action at IdP B | Ask B to disable/terminate if supported |
| App A session cookie | Yes | Invalidate session, re-check entitlement |
| Refresh token | Possibly | Revoke/rotate/delete at issuer and app |
| Self-contained JWT access token | Possibly until expiry | Short TTL, dynamic permission check, or token denylist per architecture |
| Reference token | Depends on introspection | Check `active` and grant status |
| PAM privileged session | Possibly | Terminate session, revoke credentials/checkouts |

**Immediate permission revocation** is achieved only when enforcement points have mechanisms to deny. If a resource server checks only the signature of an issued JWT without checking current state, the token can remain usable until expiry. Never promise a zero residual window if the architecture cannot support it.

### 7.4. Privileged and infrastructure access

For production or system administration rights:

- Revoke JIT elevations, privileged accounts, administrator groups, and cloud admin grants;
- Terminate PAM/jump-host/remote-support sessions where supported;
- Revoke SSH certificates/keys or access to hosts, repositories, and CI/CD pipelines;
- Handle shared accounts/vault checkouts per policy; rotate credentials whenever secrets were shared;
- Verify revocation effectiveness at the actual target host/API/system;
- Document ongoing incomplete maintenance tasks for safe handover.

For legacy systems forcing shared technical accounts, removing one guest is not enough. Identify everyone who received credentials, host rights, and secret status; prioritize migrating to individual identities with PAM long term.

## 8. Step 3: revoke workloads, service accounts, and integrations

A severe mistake is completing human offboarding while leaving B's API client running. Workloads usually **have no HR resignation event** and can run every minute for years.

### 8.1. Common workload groups

| Workload / credential | Where it lives | Leaver action |
|---|---|---|
| OAuth 2.0 client | Authorization server | Disable/delete registration per policy, revoke grants and refresh tokens if any |
| API key | API gateway/application | Revoke key, verify requests are denied |
| Service account | Cloud IAM, SaaS, OS | Disable identity/role assignments, manage tokens/keys |
| mTLS client certificate | PKI/gateway/mTLS trust store | Revoke/distrust certificate or mapping per system capability |
| Workload federation trust | IAM/STS | Remove trust mapping or B-specific audience/subject policy |
| CI/CD credential | DevOps/secret manager | Remove deploy permissions, rotate secrets, revoke tokens |
| Webhook subscription | App/integration broker | Disable endpoint/secret, verify events stop firing |
| Data synchronization job | Scheduler, ETL/queue | Stop job, strip read/write rights, handle backlogged data |
| Long-lived shared secret | Multiple services | Rotate where shared; avoid disrupting other valid partners |

### 8.2. An OAuth token does not equal complete access control

Suppose client B holds an OAuth access token with scope `orders.status.write`. When B's contract ends, A's API must deny new operations **even while the token remains unexpired**, if policy demands immediate revocation and the resource server can evaluate relationship status. A token with valid signature, audience, and scope still has no grounds to read/write data once the contract is terminated.

At the resource server:

~~~text
authorizePartnerClient(token, resource, action):
    validateTokenAndClientBinding(token)
    client = lookupTrustedClient(token.clientId)
    if client.status != "active": DENY
    relationship = lookupRelationship(client.relationshipId)
    if relationship.status != "active": DENY
    if now >= relationship.expiresAt: DENY
    if resource.tenantId != client.tenantId: DENY
    if action not in client.approvedActions: DENY
    if not tokenAllowsAction(token, action): DENY
    ALLOW
~~~

Pseudocode assumes the resource server receives sufficiently reliable state data. In practice, verify issuer, signature/introspection, audience, expiry, scope, and client ID binding appropriate to the token/delegation type. **Never trust a `clientId` string self-asserted in the request body**.

### 8.3. Safe rotation and revocation

If B and C previously shared a credential (a design to avoid), revoking the shared key can break C. Build separate clients/secrets per partner, environment, and purpose. While unwinding a legacy shared secret:

1. Identify all consumers and accountable owners;
2. Issue replacement credentials for remaining valid workloads;
3. Migrate those consumers to new credentials via a verified workflow;
4. Revoke the old secret and test that B is denied while C keeps working;
5. Log the exception and plan to eliminate shared configs.

In a leaked-key incident, immediate revocation may be mandatory, accepting controlled disruption. Replacing a secret is a technical action **distinct from** handling data/contractual obligations.

## 9. Step 4: handle federation, SSO, and SCIM

### 9.1. Remove technical trust only within exact scope

In B2B federation, A may trust B's IdP via **OIDC** or **SAML**. Full offboarding of B may include tearing down issuer/entityID configs, client registrations, signing certificate trust, domain routing, account linking, or federation broker mappings.

Yet never assume **one issuer = one partner = one contract**. One shared IdP can authenticate multiple organizations; one partner can hold multiple contracts or IdPs. If only CTR-P42 ends while CTR-P51 stays active, deleting all of IdP B's trust can break P51. You must:

- Map references from each relationship to trust profiles;
- Disable relationships/grants first to block specific permissions;
- Remove partner-level trust only when zero valid dependent relationships remain;
- Keep shared broker/SCIM connector configs serving other parties;
- Test login/resources for relationships that must remain active.

### 9.2. SSO is not deprovisioning

A B user logs in via IdP B using OIDC/SAML. A receives and validates identity evidence, then issues A's application session. **Locking IdP B does not automatically delete A's guest or revoke all of A's sessions.** Conversely, A disabling local membership blocks resource permissions while B can still sign in to their own IdP—which is expected.

Specifically, **an OIDC ID token is for application authentication**, not a shared bearer access token for APIs. Revoking OAuth access tokens, refresh tokens, or sessions requires applying the right tools/issuer/resource server. SAML Single Logout and other logout standards have product-dependent support limits; never assume cross-system logout works without testing.

### 9.3. Close provisioning before deleting links

For SCIM and JIT provisioning, prevent recreating B users/grants post-offboarding. You can:

- Move the relationship to a state ineligible for provisioning;
- Set users `active=false`/remove groups at SCIM-supporting targets;
- Handle partial failures, retries, and delayed mappings;
- Revoke B-specific provisioning credentials if no shared contracts remain;
- Invalidate old invitations/links and JIT policies that auto-create guests;
- Reconcile any principals created after the cutover timestamp.

### 9.4. Reversibility after offboarding

If B returns to collaborate six months later, never auto-reactivate all old grants solely because email/user matches. Treat it as a **new Joiner or approved Mover**, verifying legal entity/contract, owner, IdP mapping, permissions, duration, and credentials; restore only what satisfies current valid need.

## 10. Step 5: data handover and retention obligations

Partner offboarding is not just an account matter. Collaboration may involve shared documents, in-flight orders, reports, personal data, backups, encryption keys, webhook payloads, or servers holding bilateral data.

### 10.1. Four distinct actions

| Action | Meaning | Example |
|---|---|---|
| **Revoke access** | Stop partner from continuing to use data/systems | Remove `tenant-B` data read permissions |
| **Transfer/return** | Hand over data or assets per agreement | Controlled export of project outputs to owner A |
| **Retain** | Preserve data/evidence for permitted or mandated period | Audit logs, transaction records, legal hold |
| **Delete/anonymize** | Erase/anonymize data when justified and approved | Copied data with no remaining processing purpose |

Never assume **revoke account = delete data** or **delete account = revoke all data shares**. External sharing links may survive; backup data has its own workflows and retention. Retain/delete/return obligations must be decided by legal/privacy/data owners per contracts, policies, and applicable laws.

### 10.2. Data transfer checklist

- Identify owners and purposes of datasets created, received, or processed by B;
- Classify data, export/transfer scope, and approvers;
- Block sync channels continuing to transmit data post-cutover;
- Reconcile existing file shares, external links, backups, and data exports;
- Preserve handover evidence, deletion confirmations, or policy holds;
- Do not delete resources A needs to keep operating just because B previously managed them;
- Constrain transition-period data access, if any, with newly approved time-bound grants.

If retention obligations apply for investigations or disputes, deletion/anonymization may need a hold under authorized approval. Access accounts can still be locked while data is preserved.

## 11. Verifying offboarding: from requested to verified

### 11.1. Technical and business states must stay distinct

| Example status | Meaning | Enough to close request? |
|---|---|---|
| Requested | Revocation request created | No |
| Authorized | Exact scope and approver confirmed | No |
| Access blocked | Primary enforcement points blocking new access | No if unprocessed targets remain |
| Revocation applied | Target system reported removing grant/credential | No without verification |
| Verification pending | Comparing expected vs. actual permissions | No |
| Verified | Confirmed in-scope permissions revoked, with evidence | Can close if no other obligations remain |
| Exception open | App/scope unverified or unrevocable | Needs owner, risk-reduction control, and tracking |

Some organizations define an extra state **contained**, meaning dangerous access is blocked while remediation is incomplete. Never present `contained` as equivalent to all permissions deleted.

### 11.2. Reconciling desired state and actual state

**Desired state**: per offboarding decision, relationship CTR-P42 is terminated with zero dependent grants remaining.

**Actual state**: SaaS app still holds a direct share for guest U; API client W is disabled yet refresh tokens or auxiliary endpoints remain unchecked.

Reconciliation must locate discrepancies:

~~~text
reconcileOffboarding(relationshipId):
    relationship = loadRelationship(relationshipId)
    expected = computeExpectedAccessAfterTermination(relationship)
    actual = queryTargetsForPrincipalsGrantsAndCredentials(relationshipId)

    differences = compare(expected, actual)
    for difference in differences:
        createRemediationTask(
            systemOwner=difference.owner,
            scope=difference.scope,
            risk=difference.risk
        )
    return verifyAgainAfterRemediation()
~~~

This is **pseudocode**. Not every system has the same APIs or permission visibility. When automated queries are impossible, gather appropriate evidence: ACL exports, test execution outputs, app-owner confirmations, or denial logs. Explicitly note unverified portions.

### 11.3. Negative and positive testing

Test that **the revoked partner holds zero permissions**, while also testing that **other partners with valid rights remain unaffected**.

| Test | Expectation |
|---|---|
| B user U attempts new login post-cutover | Denied matching the offboarded relationship scope |
| U uses old session to access P42 | Backend DENY once P42 grant is revoked |
| W's old OAuth token calls P42 API | DENY or token invalidated per deployment mechanism |
| W requests new token with old client credential | Denied if client disabled |
| SCIM/JIT tries recreating B guest | Grants no rights violating relationship state |
| Guest U accesses P51 under still-valid contract | ALLOW if P51 scope preserved per policy |
| Partner C user X uses shared portal | Still allowed if C is outside offboarding scope |
| B's repo/CI/CD | Deploy or code-read rights denied |
| Direct shares and old URLs of B | Unable to access revoked content |
| Internal A user operating the system | Not erroneously revoked by partner rules |

For security tests, use only authorized test accounts/credentials and suitable environments. Never probe C's sensitive data outside authorization to verify; use representative test data or fixtures.

### 11.4. Closure evidence

An offboarding record should answer:

- Who approved and when did it take effect?
- Which systems/relationships were in scope?
- Which principals, groups, clients, and credentials were processed?
- What results did target systems return, when, and by whom?
- Which test requests returned DENY?
- Which out-of-scope valid rights were tested and confirmed ALLOW?
- What unresolved exceptions exist, who owns them, temporary controls, and due dates?
- What data was handed over/retained/deleted per approval?

Never write secret token contents into logs; record outcomes, reference IDs, and correlation IDs sufficient for traceability.

## 12. State machine and execution sequence

~~~mermaid
stateDiagram-v2
    [*] --> Planned: Confirm event and scope
    Planned --> Inventoried: List humans, machines, grants, trust, data
    Inventoried --> Blocked: Lock permissions and new provisioning
    Blocked --> Revoking: Deprovision and revoke credentials
    Revoking --> Verifying: Collect target system state
    Verifying --> Remediating: Drift detected
    Remediating --> Verifying: Fixed, re-reconcile
    Verifying --> Verified: In-scope permissions invalidated
    Verified --> Archived: Store evidence, handle retention
    Archived --> [*]
~~~

In urgent incidents, **Blocked** may occur before inventory completes; inventory, revocation, and verification continue after containment. The state machine is not a mandatory protocol—it simply illustrates why one must never jump straight from request to completed without verification.

### 12.1. Multi-system workflows and partial failures

Offboarding might succeed at the IdP, fail at SaaS, and time out at the API gateway. Good design must:

1. Record status per target, not one global success flag;
2. Perform bounded, idempotent retries where appropriate;
3. Prevent late events or flawed retries from re-granting permissions;
4. Escalate errors involving sensitive permissions;
5. Maintain temporary ingress/API blocks if one target lags;
6. Re-reconcile after a target recovers;
7. Notify the sponsor of unverified exceptions.

### 12.2. Identification and versioning of revocation commands

Because multiple events can overlap, bind each command to partner ID, relationship ID, principal/grant ID, version, and correlation ID. If a stale re-grant event arrives after a revoke decision, policy must check the latest state before applying.

A common principle is **never letting an older decision overwrite a newer security state**. Implementation can use optimistic concurrency, idempotency keys, or event versions per platform capability.

## 13. Emergency offboarding: isolating during incidents

### 13.1. When is it triggered?

Examples: vendor B's credentials leaked; B compromised with adversaries potentially holding live tokens; cross-tenant access behavior observed; contract urgently suspended for security breach; an integration of B exploited for unauthorized data downloads.

Trigger authority, contacts, and scope must be specified in the incident response plan. Never assume a lone sponsor holds full authority to alter security policies or wipe data.

### 13.2. Priority order

1. **Containment:** lock relationship/identity/grants or block at gateway/PAM/IdP per scope to stop new access and dangerous actions.
2. **Credential response:** revoke/rotate exposed tokens, keys, certs, client registrations, and secrets; handle related workloads.
3. **Session control:** terminate active sessions where supported; check unexpired JWTs or sessions.
4. **Preserve evidence:** retain logs and forensic evidence; avoid destroying needed data.
5. **Scope confirmation:** review partners and services sharing trust/credentials to avoid unintended blast radius.
6. **Remediation and verification:** remove actual permissions, test access policies, and summarize anomalies.
7. **Controlled recovery (if any):** restore rights only through fresh approvals, never restoring all permissions from old snapshots.

### 13.3. Shared infrastructure scenario

B and C share an OIDC broker or API gateway. When blocking B, do not shut down the entire gateway if per-partner/client rules can apply. If a truly shared credential leaked, risk may force broader blocking; provide notifications and verified recovery plans for affected valid parties.

### 13.4. Impact assessment

Items typically monitored:

- API accesses denied after blocking;
- Whether workloads can still fetch new tokens or use old tokens;
- Whether data was downloaded/exported right before cutoff;
- Any config, permission, or secret changes made by affected accounts;
- Operational recovery capability and notification obligations.

Restrict data retention and log access per policy. Concluding a breach occurred must rest on evidence, not inference from a single failed login.

## 14. Partial offboarding and re-engagement

### 14.1. One partner, multiple contracts

A company may both sell goods to A and maintain A's applications. These two relationships have distinct resources and owners. When the maintenance contract ends:

- Revoke support-team grants, CI/CD permissions, PAM, and support API clients;
- Keep product distribution permissions if that contract remains active and approved;
- Verify shared principals lost exact maintenance grants yet still operate in their distribution roles;
- Keep federation configs needed by the remaining relationship;
- Review permissions lacking clear provenance rather than assuming they belong to the active contract.

### 14.2. Mover, Leaver, and Joiner can overlap

During a vendor transition, the new team may onboard before the old team offboards to avoid service disruption. Bound the overlap window, clarify owners, data, approval rights, and cutoff criteria for old access. **Never use transition needs to justify indefinite admin access**.

When B returns after an absence, run a **fresh verification and approval workflow**, never automatically restoring old roles, OAuth scopes, and credentials solely because the business name or email matches.

### 14.3. Time-bounded exceptions

A workload may need to keep submitting order-completion data after the main contract ends. Exceptions require:

1. Explicit approval by business owner and resource owner;
2. Separating transition grants/relationships from the closed relationship if needed;
3. Tight action, data, token, tenant limits and short duration;
4. Separate monitoring and verification, with a hard stop date;
5. Reflecting it as a controlled exception rather than calling full offboarding `verified` while live access remains.

## 15. Auditing, access reviews, and KPIs for offboarding

### 15.1. Audit events required

| Event group | Traceability info |
|---|---|
| Offboarding requested | Partner, relationship, reason, source, approver |
| Scope/inventory captured | List of principals, grants, clients, resource owners |
| Relationship disabled | Old/new status, policy version, timestamp |
| User/guest deactivated | Principal, target system, outcome |
| Group/role/share removed | Before/after entitlements, tenant, resource |
| Client/key/cert revoked | Reference ID, owner, method, timestamp |
| Federation/SCIM changed | Old/new trust/mapping, impact on other relationships |
| Session/token handled | Revocation method, limitations, and effectiveness |
| Verification completed | DENY/ALLOW test outcomes, targets, correlation ID |
| Exception opened/closed | Owner, risk, compensating controls, deadline, and result |
| Data retention/disposal | Approval, data types, managed objects |

Records must resist tampering, protect personal data, and follow retention schedules. Never store usable credentials in evidence; store checksums/references when confirming work.

### 15.2. Quality-reflecting KPIs

| KPI | Interpretation |
|---|---|
| Time to block new access | From valid event until enforcement points block new access |
| Time to verified revoke | From event until in-scope targets confirm revocation |
| Residual access count | Principals/grants/clients retaining permissions post-cutover |
| Offboarding coverage | Percentage of inventoried apps/credentials verified |
| Reprovision after revoke | Accounts or rights unlawfully recreated |
| Long-lived credentials remaining | Unrevoked or unrotated secrets/keys/clients |
| Partial failures and exceptions | Failed targets or targets lacking verified evidence |
| False-positive impact | Valid principals/partners erroneously blocked |
| Late lifecycle signal | Delay from partner-side change until A's IAM receives it |

No single default SLA fits every system; prioritize by risk, data sensitivity, and contractual obligations. A request closing quickly on a dashboard without cloud/API coverage is not a good result.

## 16. Case study: ending a distribution contract while keeping a support contract

Company A operates a B2B platform for two partners B and C. B holds **distribution contract CTR-P42** and **technical support contract CTR-P51**; C holds its own contract CTR-C. B uses a shared OIDC IdP for staff across both projects. B's API client W syncs P42 orders; service account T checks P51 logs.

### 16.1. Pre-offboarding map

| Principal | Identity source | Originating relationship | Actual permissions |
|---|---|---|---|
| U, B sales staff | OIDC IdP B + guest A | CTR-P42 | Read P42 orders in `tenant-B` |
| V, B support engineer | OIDC IdP B + guest A | CTR-P51 | Read P51 logs and production JIT via PAM |
| W, B API client | B's dedicated OAuth client | CTR-P42 | Update P42 order statuses |
| T, support workload | Service account/workload identity | CTR-P51 | Read P51 telemetry/logs |
| X, C employee | SAML IdP C + local user A | CTR-C | Read `tenant-C` reports |

On Nov 30, contract CTR-P42 expires. Contract P51 continues for three months and C is unaffected.

### 16.2. Cutover plan

| Relative timing | Task | Owner |
|---|---|---|
| Before cutover | Verify terms, inventory all P42 grants, client W, file shares | Sponsor, IAM, app owner |
| Before cutover | Verify W is not shared with P51; prepare order data for handover | API/data owner |
| At cutover | Set CTR-P42 terminated, lock JIT/SCIM provisioning for P42 | IAM |
| At cutover | Remove U from P42 groups, revoke P42 shares and grants | IAM/app owner |
| At cutover | Disable W, revoke credentials and P42 API permissions | API/platform owner |
| After cutover | Handle P42 sessions/tokens, reconcile apps, and test permissions | IAM/Security |
| After cutover | Confirm V and T still access P51 within scope; C's X keeps working | App owner |
| On completion | Store evidence and process P42 data per policy | Sponsor/Legal/Data owner |

### 16.3. Decisive tests

**Test 1 — User U:** U can still authenticate at IdP B, yet local P42 membership lost access. A request reading a P42 order must return **DENY**. If U holds other valid P51 access, that access is evaluated independently.

**Test 2 — Client W:** W uses an unexpired OAuth token to call the P42 order-update API. Because relationship CTR-P42 is terminated, the resource server must return **DENY** if policy supports checking current state. W also cannot obtain new tokens once client registration is disabled.

**Test 3 — Engineer V:** V remains under CTR-P51 with scoped log-read roles. A must not lock all of IdP B or delete guest V just because P42 expired.

**Test 4 — Partner C:** X logs in via SAML IdP C and reads `tenant-C` data normally. This confirms shared configurations at A were not accidentally blocked.

**Test 5 — Direct share:** A P42 document was previously shared directly with U by an A employee. If IAM removes only the P42 group, U may retain access via that ACL. Reconciliation must catch it and the app owner must revoke the direct share.

### 16.4. When B ends all relationships three months later

When CTR-P51 also concludes, perform full offboarding for V, T, PAM, and B's federation bindings if no shared relationships remain. Start from relationship status, revoke grants, handle workloads and sessions, remove applicable trust, then verify applications and data. Never reuse CTR-P42 evidence to assert all of B has been offboarded.

### 16.5. Lessons from the case study

A good workflow proves not only that **unauthorized users were denied**, but also that **users and workloads retaining valid access remain unaffected**. This is critical when multiple contracts share an IdP, network gateway, or multi-tenant application.

## 17. Practical runbook: offboarding a B2B relationship

The runbook below outlines operational sequence and verification criteria, not ready-to-run production commands. Exact state names and endpoints depend on the system.

### Phase A — Confirmation and scoping

1. Receive termination request with `partner_id`, `relationship_id`, `effective_at`, event source, and approver.
2. Confirm sponsor, resource owner, vendor/partner manager validated exact scope.
3. Identify shared IdP/SCIM/credentials and remaining active contracts.
4. Export affected humans, workloads, grants, sessions, and target applications.
5. Flag ownerless items and systems incapable of automated verification.

**Gate criteria:** clear picture of what to block, what to keep, and who owns error handling.

### Phase B — Blocking use and provisioning

1. Set relationship to `terminated`/`suspended` in policy and grant stores.
2. Verify APIs/backends deny actions tied to the blocked relationship.
3. Disable invitations, JIT, delegated admin, and SCIM grants dependent on the relationship.
4. Terminate active privileged sessions if within revocation scope.
5. Watch for signs of stale jobs attempting to recreate permissions.

**Gate criteria:** no status-violating provisioning paths remain and critical enforcement points are denying.

### Phase C — Per-system revocation

1. Remove memberships, groups, and grants tied to the contract.
2. Disable local guests/users only if zero other valid relationships remain.
3. Destroy sessions/refresh tokens where supported; handle access tokens per resource-server capability.
4. Disable related service accounts, API clients, keys/certificates, webhooks, and workload trusts.
5. Remove shares, ACLs, repositories, CI/CD, VPN/ZTNA, cloud grants, data-access rights.
6. Remove IdP trust/SCIM connectors only when zero valid dependencies remain.

**Gate criteria:** all targets report `applied` or have explicit exceptions with interim containment.

### Phase D — Reconciliation and closure

1. Compare desired/actual access per principal/client/grant.
2. Run DENY test cases on revoked resources.
3. Run ALLOW test cases on remaining valid relationships to catch false positives.
4. Assign remediation to owners of incomplete targets and re-check.
5. Save audit events, timestamps, approvals, outcomes, and verification limits.
6. Confirm data disposition: return/retain/delete per authority.
7. Close request once `verified` criteria are met, or document open exceptions.

**Completion criteria:** zero in-scope permissions remain at verified enforcement points and every exception is transparently managed.

### Illustrative offboarding plan template

~~~yaml
offboarding_request:
  request_id: "OFF-2026-042"
  partner_id: "partner-B"
  relationship_id: "CTR-P42"
  trigger: "contract_expired"
  effective_at: "2026-11-30T17:00:00Z"
  approved_by: "resource-owner-A9"
  sponsor_id: "sponsor-A17"
  mode: "planned"
  keep_relationships:
    - "CTR-P51"
  affected_principals:
    - "external-user-U"
    - "oauth-client-W"
  operations:
    - "block_new_provisioning"
    - "revoke_scoped_grants"
    - "terminate_relevant_sessions"
    - "disable_scoped_workloads"
    - "verify_downstream_access"
  verification:
    require_negative_access_tests: true
    require_unaffected_relationship_tests: true
    require_target_reconciliation: true
~~~

This is a sample record, not an IAM product schema. Identifiers and timestamps are illustrative. Real implementations must support versioning, auditing, restricted plan visibility, and idempotent processing.

## 18. Anti-patterns to avoid

| Anti-pattern | Consequence | Appropriate mitigation |
|---|---|---|
| Disabling users only at IdP B | Local grants, sessions, API clients stay usable | Offboard at A and target systems |
| Deleting guest without tracing grants | Shares/ACLs survive, hard to trace | Inventory, revoke, verify before deleting |
| Treating B's contract end as deleting all shared issuers | Other valid partners/relationships break | Separate partner, contract, trust references |
| Forgetting service accounts and OAuth clients | Workloads keep calling APIs post-contract | Manage workloads as distinct principals |
| Revoking API keys yet skipping webhooks/queues | Data keeps pushing or jobs keep running | Inventory full integration surface |
| Removing only central groups | Manual target-app permissions persist | Downstream reconciliation |
| Not blocking JIT/SCIM before deleting users | Accounts or roles get recreated | Relationship-based provisioning guards |
| Treating unexpired tokens as valid access | Old JWTs keep accessing | Re-check policy/introspection/appropriate TTL |
| Mishandling shared credentials | Revoke breaks C or lets B keep secret | Isolate and controllably rotate credentials |
| Wiping all logs right at offboarding | Impossible to audit/investigate | Retention and evidence protection |
| Reporting completed when ticket closes | Lacks proof of actual enforcement | Separate `requested`, `applied`, and `verified` |
| Skipping ALLOW tests for remaining authorized users | Accidentally blocks other partners/tenants | Regression tests on unrevoked scopes |
| Deciding based solely on last login | Misses rarely used sensitive rights | Review contracts, grants, and workloads |
| No owner for revocation errors | Exceptions linger indefinitely | Assigned remediation with SLAs |
| Auto-restoring all roles when partner returns | Old excess rights reappear | Fresh Joiner/approval, least privilege |

## 19. Self-check questions and scenarios

**Question 1.** B's contract P42 ends yet P51 stays active. Should IAM lock all of IdP B?

**Answer:** Not by default. Revoke grants/relationships dependent on P42, keep approved P51 rights, and remove IdP trust only when zero valid relationships still use it.

**Question 2.** IdP B disabled U. Can we assume U definitely can no longer access A?

**Answer:** No. App sessions, access tokens, local guests, groups, ACLs, and target-system rights at A can persist. Block and verify at the right enforcement points.

**Question 3.** IAM deleted a guest, yet the document app still shares files directly with the old email. What issue is this?

**Answer:** Unrevoked target-app permissions—i.e., residual access. Reconcile direct shares/ACLs, strip rights, verify requests deny, and record evidence.

**Question 4.** Why must new permission-creation paths be locked before finishing grant deletion?

**Answer:** SCIM/JIT or stale jobs can recreate accounts/groups/grants just revoked. Policies must check relationship state and block status-violating issuance.

**Question 5.** B's API client W still holds a valid JWT after the contract expired. How should this be handled?

**Answer:** Disable client, revoke credentials/grants, end tokens/sessions where supported; resource servers must deny requests per relationship and entitlement state. If relying solely on offline JWT verification, document the revocation window up to expiry and mitigating controls.

**Question 6.** Why not immediately delete all data B previously processed?

**Answer:** Data may belong to A, carry handover/retention obligations, or support investigations and accounting. Revoking access differs from returning, retaining, and deleting; data decisions belong to authorized owners and policies.

**Question 7.** How do we prove offboarding is complete?

**Answer:** Have inventory and scope, revocation evidence from target systems, DENY test outcomes for revoked rights, ALLOW test outcomes for remaining valid partners, and zero unresolved critical exceptions.

**Question 8.** B and C share one gateway. Should blocking B stop the entire gateway?

**Answer:** Apply partner/client/grant-scoped blocks if infrastructure supports it, avoiding impact on C. If a shared secret leaked forcing wider blocks, manage disruption and verified recovery.

**Question 9.** A B OAuth client has an owner who resigned long ago. What is missing?

**Answer:** Workload lifecycle and ownership governance. Identify a new technical/business owner, associated rights, expiry, and credentials; when the integration ends, revoke the client rather than just handling the former employee's guest.

**Question 10.** B returns after six months using the old email/issuer. Can previous grants be restored?

**Answer:** Not automatically. Verify contract, sponsor, identity source, duration, and fresh approvals; grant only rights matching current need to avoid privilege creep.

## 20. Practical summary

Successful partner offboarding achieves **two goals simultaneously**:

1. **Halt invalid access:** zero remaining creation paths; sessions/tokens/credentials and grants inside termination scope must be neutralized at enforcement points.
2. **Preserve valid access and data:** avoid locking unrelated contracts/partners, preserve audit evidence or mandated retained data, and avoid disrupting workloads approved under independent relationships.

The workflow can be remembered as:

**Verify event → scope → inventory → block access/new issuance → revoke humans and machines → handle federation/sessions/tokens → reconcile → verify → preserve evidence.**

In **Joiner–Mover–Leaver**, partner offboarding is a broad-scope Leaver spanning multiple identities and relationships. Coordinating **IdP, SSO, SCIM, RBAC/ABAC, PAM, service accounts, sponsors, resource owners, and auditing** reduces residual access **verifiably**, rather than merely marking a contract or account closed.
