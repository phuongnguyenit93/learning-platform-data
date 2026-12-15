# Migrating Hostnames, Realms, or Identity Systems

Migrating an identity platform alters a trust anchor that many applications rely on simultaneously. Moving data cleanly is not enough: users must resolve to the exact same person, permissions must not widen, MFA must still satisfy policy, and applications must distinguish valid tokens from tokens originating from unexpected sources.

Three common scenarios are changing Keycloak's public hostname, moving users to a different realm, and migrating from Keycloak to another identity system or vice versa. They can happen together, yet should be analyzed separately to reduce how many assumptions must be proven in a single cutover.

This lesson focuses on migration planning, identity mapping, and OIDC/SAML contracts—independent of connected applications' programming languages.

## 1. Identify the Exact Scope of Change

| Scenario | What May Change | Primary Risks |
|---|---|---|
| Swap backend servers while keeping public URL | Infrastructure, IPs, certificates, database, or topology | Service outage, out-of-sync keys and configs |
| Change public hostname | Issuer/endpoint URLs per config, cookies, external IdP callbacks | Clients reject tokens, lost sessions, old action links break |
| Move to another realm | Identity namespace, realm URL, clients, roles, groups, policies | Misidentified users, broken app links, wrong permission grants |
| Switch identity systems | Issuer, subject, MFA mechanisms, claims schema, sessions, admin | Protocol incompatibility and lost account lifecycle control |
| Split or merge tenants | Data and permission boundaries | Identity or permission bleed across organizations |

Never assume one hostname equals one realm, or one realm maps one-to-one with a business tenant. Before migrating, map the relationships among tenants, realms, clients, users, and application data.

Also distinguish admin URLs, internal URLs, and the identity URL seen by clients. Changing an admin address need not change the issuer; changing the issuer profoundly impacts trust contracts even if the login page looks identical.

## 2. Issuer and Subject Are the Foundation of Identity Mapping

### 2.1. Do Not Use Email as the Default Migration Key

In OIDC, applications must interpret `sub` within the context of `iss`. A common external identity key model is:

```text
External identity = (issuer, subject)
```

Two tokens sharing the same `sub` under different issuers do not automatically represent the same person. Emails can change, be recycled, remain unverified, or appear across multiple organizations. Usernames can also collide or change.

If an application stores resource ownership by email and auto-merges accounts post-migration, users can lose data or gain access to someone else's data.

A safer pattern maintains a stable internal application identifier paired with a provenance-tracked link table:

| Internal ID | Old Issuer | Old Subject | New Issuer | New Subject | Verification Basis |
|---|---|---|---|---|---|
| user-1042 | `https://login-old.example.test/realms/staff` | old-sub-17 | `https://login.example.test/realms/workforce` | new-sub-991 | Verified source ID and approved linking workflow |

This table is a data model inside the application or migration orchestrator, not a table to inject directly into Keycloak's database.

### 2.2. Build a Verifiable Mapping Table

Mapping sources can be a stable HR identifier, an immutable directory ID, or a workflow where the user proves ownership of both accounts. Trustworthiness must be assessed per source.

The mapping table must detect:

- One source account linked to multiple target users unintentionally.
- Multiple source accounts collapsed into one target account without approval.
- Accounts lacking a sufficiently trusted source identifier.
- Email, username, or identifier collisions across tenants.
- Departed, locked, or investigated users.

Resolve these conflicts before broad login cutover. Never auto-merge accounts solely on matching email strings.

### 2.3. Do Not Assume Subject Stays Identical Across Realm Moves

Copying, importing, or recreating users can alter identifiers depending on the method and target system. Even when the `sub` string remains unchanged, the issuer may have changed.

Gather evidence from live test tokens for each user group, including local users, federated users, and externally brokered IdP users. Never infer identity contracts just because names or emails look the same.

## 3. Changing Hostnames: Keep the Trust Anchor or Establish a New One?

### 3.1. Keeping the Public Identity URL

If the goal is purely infrastructure migration, retaining a stable identity hostname reduces client-side changes. DNS or routing can point the same public URL to the new system.

Even then, you must still prove:

- Issuer and published endpoints preserve the exact contract.
- The target serves expected data, clients, and key material per plan.
- TLS, proxies, cookies, and public paths work cleanly.
- Authoritative write ownership is defined; no two separate datasets accept unintended writes.
- Unexpired tokens and JWKS caches are handled accurately.

Sharing a hostname does not make two systems the same logical service. Never run two independent datasets under the same issuer without a supported consistency design.

### 3.2. Intentionally Changing the Issuer URL

Example:

```text
Old issuer:
  https://sso-old.example.test/realms/customer

New issuer:
  https://login.example.test/realms/customer
```

In many deployments, changing the public hostname alters the issuer and endpoints; confirm actual discovery output under your exact config. When the issuer changes, clients and protected resources need a trust update plan.

Never fix errors by disabling issuer validation or trusting any issuer sharing one keyset. Trusted issuer lists must stay explicit and bound to exact metadata, keys, audiences, and policies.

### 3.3. HTTP Redirects Do Not Replace Protocol Migration

Browser redirects from the old hostname to the new hostname may help certain user entry paths, yet do not prove the following work:

- Clients calling token or discovery endpoints with strict redirect rules.
- APIs checking exact issuer strings inside tokens.
- Redirect URIs registered at external IdPs.
- Previously issued action links.
- Hostname-bound cookies and credentials.

Never casually redirect credential-bearing requests across hostnames. Configure proper endpoints and contracts on participating parties rather than hoping client libraries follow redirects.

### 3.4. Cookies, WebAuthn, and Existing Action Links

Browser sessions rely on cookies and hostname scope. Changing hostnames may require users to re-authenticate. Never copy cookies or widen cookie domains excessively just to skip re-login.

For WebAuthn/passkeys, credential usability depends on RP ID and related origin rules. Hostname changes must be evaluated against actual RP IDs; never assume every passkey works on a new domain or every domain shift has the same impact. Re-enrollment plans and proper account recovery paths may be required.

Already-sent password reset, email verification, and action links also need a plan: handle safely during transition or invalidate and reissue. Never leave an old hostname exposed indefinitely without clear ownership, valid certificates, and monitoring.

## 4. Moving Realms: Migrating the Authorization Model Too

A realm encapsulates identity configurations and policies. Realm migration is more than moving a list of users.

### 4.1. Inventory to Migrate or Recreate

| Component | Verification Questions |
|---|---|
| Users | Are IDs, lock status, emails, and required actions accurate? |
| Clients | Are protocols, auth methods, redirect URIs, and scopes equivalent? |
| Roles/groups | Do structure, membership, composite roles, and effective permissions keep intended meaning? |
| Mappers | Do claims and SAML attributes keep right names, types, sources, and targets? |
| Flows | Do MFA, recovery, and IdP linking enforce identical security decisions? |
| Federation | Are external stores, source IDs, and update triggers accurate? |
| Keys/secrets | What migrates, what rotates/reissues, and which parties need updates? |
| Themes | Do login, error, MFA, and email templates work? |
| Sessions/token policies | Are continuation, expiry, and re-login behaviors agreed upon? |

Export/import tools and admin APIs have version-specific scopes and constraints. Verify them against your exact data and goals; never treat a realm export file as proof that all runtime state and external dependencies migrated.

### 4.2. Identical Role Names Do Not Guarantee Identical Meaning

An `admin` role in the source realm might govern one application, while carrying broader scope in the target model. Map based on actual privileges, not strings.

Example permission mapping table:

| Source Permission | Target Permission | Rule |
|---|---|---|
| customer-read | customer-view | Migrate if user still belongs to valid tenant |
| customer-admin | tenant-manager | Migrate only after verifying tenant scope |
| legacy-superuser | Do not auto-migrate | Review case-by-case and grant only as needed |

Absent an approved mapping, treat it as an exception to resolve rather than granting broad privileges so users "do not lack access." Simultaneously provide support workflows so valid users are not stranded indefinitely.

### 4.3. Splitting or Merging Tenants

When merging realms, preserve tenant boundaries inside identities, permissions, and access conditions. When splitting realms, identify which users need accounts across multiple targets and which app resources still belong to one person.

Test cases must include colliding names/emails under realistic policies and users spanning multiple organizations. Verify at target APIs or apps that Tenant A users cannot access Tenant B data.

## 5. Switching Identity Systems: Assessing Data Portability

### 5.1. Build a Portability Matrix

| Data Type | Approach to Consider | What Must Not Be Assumed |
|---|---|---|
| User profiles | Import via supported APIs/tools | All attributes share identical types and meanings |
| Passwords | Migrate supported hash formats or plan resets | Plaintext passwords can be extracted from hashes |
| MFA | Assess per method, format, and key model | Every MFA credential is portable |
| Passkeys/WebAuthn | Check RP ID, origin, and export/import support | Changing provider/hostname keeps working unchanged |
| Roles/groups | Map permission models by business semantics | Matching names means equivalence |
| Clients | Recreate configs and verify auth methods | All secrets/keys and options import cleanly |
| Sessions/tokens | Expiry, re-login, and transitional trust plans | Active sessions carry over to the new system |
| IdP links | Rebuild links using verified identifiers | Email matching preserves every account cleanly |
| Logs | Retain and access securely in appropriate store | Migrating users brings audit history along |

Never edit another product's database tables directly to force an import. Pick supported mechanisms and prove they preserve critical invariants.

### 5.2. Passwords and MFA Require Dedicated Plans

If two systems lack compatible password hash formats under an approved procedure, plan password resets or transitional login flows. Never ask users to send passwords to migration teams, never log passwords into migration files, and never try cracking hashes back to plaintext.

Some MFA methods rely on shared secrets, keys, or hardware bindings. Moving such material, when supported, requires credential-grade protection. If non-portable, design re-enrollment with ownership verification and anti-account-takeover controls.

Changing MFA methods can also change assurance levels. Never treat basic email confirmation as an equivalent replacement for a stronger factor unless policy approves it.

### 5.3. Using the Old System as a Login Bridge

A transitional option is brokering the old system as an external IdP for the new system, if supported and compliant with security requirements. Users prove identity via existing auth flows and link at the target under verified rules.

This can reduce immediate password migration yet retains dependence on the old system. Specify:

- How accounts link without relying solely on email.
- Acceptable trust levels and authentication context.
- How account lockouts, offboarding, and permission revocations propagate on both sides.
- Bridge retirement deadline and target credential enrollment plans.
- How users transition if the old system goes offline.

Never close a migration project while all users still depend on an unretired bridge without a sunset date.

## 6. OIDC/SAML Contracts During Transition

### 6.1. OIDC: Update Both Issuers and Consumers

For each client and API, determine:

- Whether old and new issuers are accepted concurrently, and for how long.
- Where discovery, token endpoints, and JWKS are fetched from.
- Whether audience and scopes change.
- How role, group, and tenant claims map into the new model.
- Which rule maps `(iss, sub)` to internal app users.
- Under what policy old-issuer tokens expire or get rejected.

If accepting two issuers during a transition window, keep trust configurations strictly separate and validate each issuer properly. Never throw both sides' keys into one bucket and accept any valid signature.

Old tokens may linger in clients or pass local API validation until expiry by design. Stopping token issuance on the old system does not instantly invalidate already-issued tokens.

### 6.2. SAML: Entity ID Does Not Necessarily Equal Hostname

SAML uses entity IDs, endpoints, and certificates with distinct roles. Changing hostnames may alter endpoints while entity IDs remain governed by explicit contracts. Inspect each actual value rather than applying blind string replacement across URLs.

Transition plans must cover:

- Which entity IDs stay unchanged and which change.
- How partners update metadata and certificates.
- Which ACS, SSO, SLO, and bindings are used.
- Whether NameID and attributes still map to the right users.
- Whether partners support overlapping certificates or configs.

With persistent/pairwise NameIDs tied to bilateral relationships, never assume switching providers yields the same value. Map and verify at each service provider to avoid accidentally spawning fresh blank app accounts.

## 7. Pre-Migration Inventory

An owned inventory establishes whether scope is complete:

| Group | Details to Record |
|---|---|
| Applications | Clients, protocols, environments, owners, criticality |
| Identities | Counts, source types, status, tenants, ID collisions |
| Permissions | Roles/groups, admin privileges, inherited rights, transition rules |
| Protocols | Issuers/entity IDs, endpoints, audience, claims, signatures, certs |
| Account lifecycle | Create, update, lock, delete, revoke, authoritative sources |
| Credentials | Passwords, MFA, passkeys, client secrets/keys, portability |
| Infrastructure | DNS, TLS, proxies, networking, system clocks, monitoring |
| Dependencies | LDAP, external IdPs, email/SMS, integration points |
| Operations | Recovery points, runbooks, user support, decision ownership |

Inventories must catch low-traffic systems, scheduled jobs, and partner integrations. Watching login logs for a single day misses a client running only at month-end.

Never record secrets directly inside the inventory. Store references to managed vaults and the owner responsible for updates.

## 8. Phased Migration Process

### Phase 1: Lock Contracts and Identity Model

Decide which hostnames/issuers stay, target realm and tenant layouts, stable internal IDs, and authoritative sources for account state. Build identity and permission mapping tables; resolve collisions prior to shifting traffic.

Also define success criteria, applicable RPO/RTO, acceptable data loss bounds, and rollback conditions. Reverting to old data can restore revoked permissions, so security objectives must sit alongside timing goals.

### Phase 2: Build and Secure the Target System

Provision target configs via supported tools. Ready TLS, DNS, proxies, keys, secrets, and external dependencies. Test account recovery and emergency admin access while the source system is unreachable.

Combining migration with a version upgrade multiplies variables to prove. Where practical, split into smaller stages to isolate faults and keep cleaner rollback boundaries.

### Phase 3: Initial Data Transfer and Verification

Migrate data in traceable batches; check counts, account status, links, permissions, and protocol outputs. Log batch IDs, timestamps, tools/methods, and skipped or failed records.

Re-runnable jobs must avoid duplicating accounts or overwriting newer edits unexpectedly. Design idempotency around stable IDs and job state—never just checking whether an email exists.

### Phase 4: Migrate a Pilot Cohort

Select a representative cohort spanning MFA users, federated users, multi-tenant users, and multiple protocols. Watch identity accuracy, permissions, and support tickets—not just login success rates.

During pilot operation, make clear where password changes, MFA enrollments, email updates, and permission edits are allowed. If both sides permit writes, build explicit consistency rules; avoid two independent sources competing over account truth.

### Phase 5: Finalize Data and Switch Traffic

Execute planned write freezes or throttling on source, apply deltas via tested mechanics, reconcile sensitive security actions, then switch clients/DNS/routing in sequence.

Never assume a final export command guarantees zero concurrent edits while exporting. Know the tool's guarantees and how the freeze point is enforced.

### Phase 6: Monitor and Decommission the Legacy System

Monitor by client, tenant, identity source, and MFA factor. After the transition window, halt issuance at source, remove legacy trust once safe, and revoke unneeded secrets/keys.

Retain audit logs, backups, and access controls per retention policy. Decommissioning legacy infrastructure must include hostnames, DNS, certificates, and service accounts so no forgotten login path remains exploitable.

## 9. Handling In-Flight Changes and Locked Accounts

A major challenge is data changing mid-migration. High-priority events include:

- Locking compromised accounts or offboarded employees.
- Revoking roles, groups, or admin privileges.
- Password changes and MFA removals or re-enrollments.
- Client secret/key rotations due to suspected exposure.
- New account creations or identity link updates.

For each event type, document authoritative source, target update path, allowed lag, and failure detection. When using queues or event streams, handle duplicates, ordering, retries, and reconciliation; receiving a message does not prove target state is accurate.

Even during a change freeze, maintain emergency procedures to lock accounts or revoke permissions. "We are mid-migration so we cannot lock accounts" is never acceptable operations. Emergency blocks must cover every still-trusted path or enforce equivalent access blocks.

## 10. Pre- and Post-Cutover Test Matrix

| Group | Mandatory Representative Checks |
|---|---|
| Identity | Existing users land in the right app accounts; no duplicates or mislinks |
| Collisions | Matching emails/usernames do not auto-merge against policy |
| Permissions | Roles/groups keep meaning; missing permissions and wrong tenants denied |
| Locked accounts | Cannot log in via old source, new target, or unintended bridges |
| MFA | Methods migrated or re-enrolled per policy; zero bypasses |
| OIDC | Code/PKCE, client auth, issuer, audience, claims, JWKS, refresh work |
| SAML | Entity ID, NameID, attributes, signatures, endpoints accurate on both sides |
| Federation/broker | New/old users, account linking, and source outages handled cleanly |
| Sessions | Re-login, cookies, old/new tokens, and logout match agreed behavior |
| Themes/emails | Pages, localization, error screens, and action links point right |
| Network | DNS, TLS, proxy, and routes from actual user/partner networks work |
| Operations | Alerts, auditing, support tools, recovery, and emergency access work |

For hostname changes, test from application and user network paths, not solely operator laptops. For identity system switches, test at resource servers to prove tokens outside the contract are rejected.

## 11. Example: Moving Employee Realm to a New System

Suppose source is realm `staff` at `login-old.example.test`, and target is realm `workforce` at `login.example.test`. An asset-management app identifies users via an internal ID and an OIDC link.

Controlled plan:

1. Inventory all apps and confirm source/target issuers from live discovery.
2. Build user mapping from verified HR identifiers; quarantine collisions for separate resolution.
3. Translate roles/groups via an approved permission table; never auto-promote legacy admin roles into platform-wide admin rights.
4. Choose strategies for passwords and each MFA factor; communicate re-enrollment where needed.
5. Update the app to bind the new `(issuer, subject)` pair to the same internal user ID per the mapping table.
6. If trust overlap is needed, explicitly configure two issuers, separate key sources, and an end date; never disable issuer/audience checks.
7. Run a pilot cohort containing locked accounts, duplicate-email cases, and MFA users.
8. Freeze source changes per plan, sync deltas, and reconcile permission revocations.
9. Cut over remaining users, monitor, then retire legacy trust per exit criteria.

The goal is users seeing the exact same application assets and accurate permissions despite the changed external identity pair. If the app creates a blank new user profile merely because the issuer changed, application-layer identity migration is incomplete.

## 12. Rolling Back After Migration: DNS Is Only One Piece

Before the target accepts writes, aborting cutover can be simpler. Once users change passwords, enroll MFA, or lose permissions on the target, reverting to source risks bringing stale data back.

A rollback plan must answer:

- Which system becomes authoritative after rollback?
- Which target-side changes must be preserved or reapplied?
- How do applications handle tokens already issued by the target?
- Must apps revert or adjust updated identity link tables?
- Which client secrets, keys, and metadata already changed at partners?
- Which users must reset credentials or re-authenticate?
- Can all those steps finish within committed recovery time?

Never treat "pointing DNS back" as the entire procedure. DNS does not restore account data, fix app mapping tables, or revoke issued tokens.

If an issue is isolated to one integration with a well-understood fix, fixing forward at the target may carry less risk than reversing all identities to source. Decide based on blast radius, confidence, and accumulated writes, with clear ownership.

## 13. Migration Closure Criteria

A migration project is complete only when:

- Every in-scope app and partner shifted trust contracts per plan.
- Users map accurately to internal accounts with no risky unresolved collisions.
- Permissions, tenants, and lock states are reconciled at the target.
- Passwords, MFA, and account recovery have usable, policy-compliant paths.
- No unowned temporary bridges or dual writers remain active.
- Overlapping issuers/certificates/keys have ended or sit under governed exceptions.
- Unneeded legacy secrets, admin privileges, and infrastructure are retired.
- Logs, evidence, and backups are retained per policy with traceable migration decisions.

The core principle is preserving the meaning of identity and authorization across system boundaries. Hostnames, realms, and providers may change; every application must still know precisely who is accessing it, from which trusted source, and what they are permitted to do.
