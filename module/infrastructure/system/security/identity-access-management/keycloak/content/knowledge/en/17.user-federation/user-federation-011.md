# Handling Duplicate Identities or Directory Identifier Changes

In user federation, duplicate identity errors are not merely two rows sharing an email. They can prevent users from logging in, break links to application data, or assign someone into another person's account. Risks rise during LDAP migrations, Active Directory consolidations, or changes to how users are identified.

Handling this properly requires distinguishing the real-world person, the directory object, the Keycloak account, and the identifier received by applications. These layers are related but not identical. Matching on a single attribute does not prove two accounts belong to the same person; changing a username does not necessarily create a new user.

This lesson presents how to investigate collisions, choose stable identifiers, and migrate links in a controlled manner within Keycloak. The principles apply to identity management platforms generally, independent of application language or framework.

## 1. Four Questions to Separate

When two accounts appear similar, answer four questions:

1. **Is it the same person?** This is a business and identity governance question.
2. **Is it the same directory object?** Inspect the stable identifier issued by the directory source.
3. **Is it the same Keycloak account?** Inspect the realm record's ID and federation links.
4. **Will applications recognize the same principal?** Inspect protocol identifiers and how applications store data relationships.

For example, employee Lan changes her surname after marriage. Both email and username change, yet the LDAP object and Keycloak account may remain the exact same one. Conversely, `sales@example.org` may be assigned sequentially to multiple people; matching email alone does not prove identical identity.

Remediation must be guided by these four answers. Simply renaming to silence an error may leave application data-linking issues unresolved.

## 2. Identifier Types in a Federation System

| Layer | Example | Meaning | Caveats |
|---|---|---|---|
| Business profile | Employee ID or contractor ID | Connects account to a business entity | Reliable only with clear issuance, uniqueness, and lifecycle rules |
| LDAP object | `entryUUID`, `objectGUID` | Identifies an object in the directory source | Can change when an object is deleted/recreated or migrated to a new system |
| Location in LDAP | Distinguished Name, commonly DN | Object address in directory tree | Can change on rename or OU move |
| Username | `uid`, `sAMAccountName`, UPN, or mapped value | Value entered by users and queried by providers | Can change, be reissued, or follow custom normalization rules |
| Email | `mail` or equivalent attribute | Contact address or login option | Can be shared, changed, or reassigned to someone else |
| Keycloak account | User ID inside realm | Ties local data to the account | Should not be inferred solely from username or email |
| Federation link | Provider and user's source identifier | Shows which source the account connects to | Same provider display name does not guarantee same provider config ID |
| OIDC principal | `iss` and `sub` pair | Identity consumed by token recipients | Check actual subject configuration; do not assume `sub` always equals admin-visible ID |
| SAML principal | IdP, NameID, and related context | Identifies principal in SAML federation | Verify whether NameID is persistent, transient, or another format |

An employee ID should only be used for reconciliation if organizational policy guarantees uniqueness and clearly governs rehires, contractor-to-employee conversions, or ID reuse. Naming an attribute "ID" does not automatically make it strong evidence.

### 2.1. Why DN Should Not Be Treated as an Immutable Identifier

Example:

```text
Before:
uid=lan,ou=engineering,dc=example,dc=org

After department move:
uid=lan,ou=platform,dc=example,dc=org
```

The DN changed, yet the user may remain the exact same directory object. Depending on technology and migration method, the object's stable identifier may stay intact.

If linking relies on an appropriate stable attribute, the system has a sound basis to recognize the old account. If reconciliation relies solely on DN, the system may mistake this for a brand-new user.

However, do not overgeneralize that directory identifiers always survive every migration type. Moving to a brand-new directory, switching forests, or deleting and recreating accounts require individual verification.

### 2.2. Representation Normalization Must Not Alter Identity

An attribute like `objectGUID` has a binary representation in LDAP and can be rendered by tools as strings or encoded data. Use consistent conversion aligned with the technology in use.

Two strings that look different are not necessarily two distinct objects; conversely, arbitrarily uppercasing, stripping diacritics, or trimming prefixes on an identifier not meant for such transforms can introduce collisions.

Normalization rules must be defined before matching and tested on known samples—never tweaked ad hoc until values appear to match.

## 3. Common Collision Patterns

### 3.1. Local Account and LDAP Account Sharing a Username

An administrator created `lan` directly in the realm. Later, LDAP also holds `lan` and federation is enabled.

The two records do not automatically merge into one just by sharing a name. The local account may hold roles, MFA, or application data distinct from the LDAP account.

Determine why the local account was created, who truly owns it, and whether it is the identity to preserve.

### 3.2. Two Providers Seeing the Same User

Two LDAP configurations might point to overlapping scopes, or the same employee might exist in both old and new directories during a migration.

Provider priority order can influence lookup paths when no link record exists yet, but it is not an identity-merging mechanism. An already-imported user typically keeps a link to the source that imported it. Changing provider order does not prove the link switched to another source.

### 3.3. Two Different People Sharing an Email

This can stem from shared mailboxes, poor data hygiene, or recycled emails. If the system allows email login, ambiguity also affects account identification during login.

Check realm policies on duplicate emails and email-as-username. Do not treat the system permitting duplicate emails as proof that applications handle that case safely either.

### 3.4. One Person with Two Account Lifecycles

A contractor converting to employee, or a rehired worker, may receive a new LDAP object. They are the same person, yet continuing the old account vs. starting fresh access rights is a business decision.

Automatically attaching a new account to all old permissions can restore privileges that are no longer valid.

### 3.5. Changing Identifier Config After Import

If a provider initially used one attribute as identifier and is later switched to another, stored links may no longer resolve the same way.

This is an identity-linking model change, not just editing a configuration label. It requires inventory, mapping, and a migration plan before applying to live data.

## 4. Distinguishing Attribute Changes from Object Changes

| Scenario | Could It Still Be the Same Directory Object? | Approach |
|---|---|---|
| Change display name or email | Yes | Update attribute per mappers and source policy |
| Change username | Yes | Check stable identifier, name collisions, and app impact |
| DN changes due to OU move within supported scope | Yes | Verify source ID stays intact and provider finds new DN |
| Move to a different directory | Cannot assume so | Build old-source to new-source mapping |
| Delete account and recreate with same username | Usually a new object | Do not relink based solely on name |
| Change provider's UUID attribute | Linking configuration changed | Treat as a risky migration project |
| Delete and recreate provider with same name | Does not guarantee keeping same provider config ID | Inspect old links, do not rely on display label |

In Keycloak, the configuration field typically named `UUID LDAP attribute` specifies the source attribute used to identify LDAP objects. Selecting the right value must happen before wide import.

Username, RDN, and UUID attribute serve different roles. Never replace all of them with a single attribute merely because that field is readable.

## 5. Investigation Workflow Before Making Fixes

### Step 1: Restrict Activities That Can Mutate State Further

While the true relationship between accounts is unknown, consider pausing automated jobs that might continue importing or overwriting affected users according to approved operational plans.

You do not necessarily need to halt the entire system. The goal is avoiding multiple uncontrolled processes modifying the same data during investigation.

If you suspect an account was mistakenly assigned to the wrong person, handle sessions and access for the affected scope via incident response procedures. Fixing link records does not automatically revoke permissions already exercised earlier.

### Step 2: Gather Evidence on Both Sides

For each case, record at minimum:

- Realm and Keycloak account ID.
- Current username, email, and account status.
- Linked provider and provider configuration ID.
- Source identifier stored or surfaced by supported administrative tools.
- Current LDAP object: DN, stable identifier, status, and owning source.
- Creation, rename, move, or delete-recreate timestamps if logs exist.
- Local roles, groups, MFA, and other identity links to preserve or revoke.
- Which identifier applications use to tie records to data.

Protect personal data and credentials. Never place MFA secrets, passwords, or tokens into investigation spreadsheets.

### Step 3: Verify from Authoritative Sources

Evidence can come from HR systems, account owners, directory admin logs, and identity owners.

Duplicate emails, similar names, or a user claiming two accounts are theirs are merely investigative leads. Evidence strength must be proportional to the access rights that could be inherited.

### Step 4: Classify Before Choosing Remediation

Group findings into four conclusions:

1. Same person, same source object; only attributes changed.
2. Same person, different source objects; decide whether to continue or split lifecycles.
3. Different people with colliding attributes; must keep separate and fix naming/identity policy.
4. Insufficient evidence; must not auto-link accounts.

This conclusion dictates the handling path and required approver.

## 6. Building a Verifiable Mapping Table

When changing sources or identifiers, build an explicit mapping table instead of a simple "match email" rule. The example below uses hypothetical data:

| Profile | Old Source ID | New Source ID | Keycloak ID to Keep | Decision |
|---|---|---|---|---|
| EMP-1042 | `old-a31` | `new-7f2` | `kc-user-1042` | Same person, approved to continue account |
| EMP-1180 | `old-b29` | `new-8e4` | `kc-user-1180` | Same person, special privileges require re-review |
| Unverified | `old-c18` | Two candidates | Unselected | Block automated processing |

This table is a reconciliation document, not an API payload or Keycloak internal data structure.

Each row should include:

- Verification basis and accountable owner.
- Uniqueness check status.
- Exceptions for service accounts, privileged accounts, or rehires.
- Dry-run and post-cutover verification results.
- Decision timestamp and change history.

Critical invariants include:

- One old source ID must not map to multiple new accounts without an explicit split decision.
- One new source ID must not absorb multiple old accounts in an automated process assuming a 1-to-1 relation.
- One Keycloak ID must never be assigned to two different people.
- Every uncertain case must be pulled out of automated processing.

Two business profiles might legitimately need merging, but that is a separate workflow. Never allow silent many-to-one merges merely because a dataset contains duplicate values.

## 7. Choosing the Canonical Account to Keep

"Which account was created earlier" or "which account has more permissions" are insufficient criteria for choosing the canonical account.

Evaluate:

| Criterion | Question to Answer |
|---|---|
| True identity | Who actually owns the account? |
| Application linkage | Which ID do apps tie orders, records, documents, or history to? |
| Current permissions | Which roles and groups remain valid? |
| Authentication factors | Which MFA devices or keys remain trusted and owned by that person? |
| External links | Are OIDC/SAML accounts or other identity providers linked to it? |
| Auditing | Can history be preserved or reconciled across the transition? |
| Tooling support | Do the deployed version and admin tools support the chosen approach? |

Keeping an ID with substantial application data minimizes disruption, but must never trade away accurate identity assignment. Accurate identity comes first.

Keycloak should not be assumed to have a universal merge operation guaranteed to combine every role, group, credential, session, and application record cleanly. Each data category needs an explicit decision to preserve, migrate, or drop.

## 8. Handling by Scenario Category

### 8.1. Duplicate Username Belonging to Two Different People

Keep the two identities separate. Fix naming rules or federation scope to prevent realm collisions.

Consider namespaced usernames by source or organization if compatible with login UX and used consistently by all components. Adding a prefix alone does not solve duplicate emails, role mappings, or identifiers already stored by applications.

Separate realms may work when administrative or tenant isolation is needed, yet switching realms changes identity context and can alter the issuer applications trust. Evaluate it as an architectural change.

### 8.2. Local User and LDAP User Are the Same Person

Confirm ownership, application data, and ID-retention needs first. Then pick a conversion approach supported by your version and admin tools.

Do not directly edit database tables or manually assign a link attribute to "force" an account to become federated. Linking may involve multiple invariants and dependent data that manual edits fail to update completely.

If no clean supported conversion path exists, a migration plan spanning both Keycloak and applications—plus user re-verification—may be necessary. Do not mask that risk by deleting an account and hoping the system auto-links properly.

### 8.3. Renaming Username on the Same LDAP Object

Verify the stable identifier stays unchanged and the new attribute is processed by mappers as intended. Check for collisions with local users or other providers.

Then test logins, profiles, and client-received identifiers. Some applications use username as their data key and may still break even if Keycloak keeps the exact same account. Fix or migrate links in those applications.

### 8.4. Moving OU or Changing DN

Confirm the object remains inside the new search scope and the bind account has read access at the new location. If moved outside Users DN or no longer matching filters, the provider may fail to find it even though UUID stayed constant.

Check both imported-user validation mechanisms and DN data used by the provider. Relocation is not merely editing a display field.

### 8.5. Deleting and Recreating with Same Username

This is usually a brand-new source object with a new stable identifier. Decide whether this is restoring the same person or a new identity reusing the name.

If a new person, never transfer old roles, MFA, external links, or personal data. If an evidenced restoration, still review current permissions and ensure old credentials can no longer grant access.

### 8.6. Moving to a Different LDAP or Active Directory

Establish old–new relations via a verified mapping table. Do not assume UUIDs across two systems are directly comparable, or that a new provider sharing a display name automatically replaces the old provider.

Preserving the source identifier is only part of the problem. Links to provider configuration IDs and Keycloak account IDs also matter. Prove the transition path is supported in your actual environment.

## 9. Phased Migration Plan

### Phase A: Inventory and Lock Rules

Document provider settings, LDAP scopes, identifier attributes, and how applications identify users. Determine the authoritative source for each attribute and permission.

Explicitly decide the target state: retain existing Keycloak accounts or create new accounts and migrate app links. Do not let import ordering decide this by accident.

### Phase B: Prepare Recovery Capability

Prepare backups and verified recovery plans per platform. Configuration exports alone do not preserve all user data and application data.

If application data also changes, recovery plans must address cross-system consistency. Restoring Keycloak alone to an earlier point can skew relationships with already-updated applications.

### Phase C: Dry-Run Mapping Without Modifying Data

Run read-only reconciliation to surface:

- Old source IDs with no target.
- One source matching multiple candidates.
- Targets claimed multiple times.
- Username or email collisions under realm policy.
- Privileged and service accounts needing special handling.

Results must be reviewable by owners before making changes.

### Phase D: Pilot on a Small Group

Pick a pilot group covering renames, groups, application roles, and MFA. Execute using supported administrative methods or migration tools matching your exact version.

Verify both new logins and application data—not just accounts appearing in the admin console.

### Phase E: Controlled Cutover

Restrict concurrent lifecycle edits during the cutover window. Coordinate old source, new source, Keycloak, and applications to prevent one person from being imported from both sides.

If two providers must coexist temporarily, explicitly define which population belongs to which source. Test overlapping scopes and provider priority; never use priority ordering as an automatic deduplication mechanism.

### Phase F: Reconciliation and Decommission

After cutover, verify IDs, permissions, MFA, app links, logins, and exceptions. Only retire the old source or service accounts once acceptance criteria are met.

Retain audit mappings per data retention policy. The old source should not remain capable of inadvertently granting access once migration is declared complete.

## 10. Pre-Execution Mapping Validation

Reconciliation rules can be expressed in language-independent pseudocode:

```text
for each old_source_profile:
    fetch new_source_candidates from approved evidence

    if candidate_count != 1:
        send to verification_queue
        do not auto-link
        continue

    if new_source_id already claimed by another mapping row:
        report many-to-one conflict
        do not auto-link
        continue

    if business_subject does not match authoritative evidence:
        report misassignment risk
        do not auto-link
        continue

    if conflicts with an existing realm account:
        route to conflict resolution workflow
        continue

    record qualified one-to-one mapping for review and execution
```

This pseudocode does not describe internal Keycloak APIs and does not execute migrations itself. Its point is making ambiguous cases surface as observable exceptions rather than picking randomly or matching the first hit.

For privileged accounts, verify post-migration permissions independently of identity mapping success. Same person does not mean every historical permission remains valid.

## 11. Preserving Links with OIDC and SAML Applications

### 11.1. OIDC: Evaluate Issuer and Subject Pair

Applications should identify principals by the `(iss, sub)` pair from properly validated tokens. Username and email are usually mutable attributes unsuitable as default durable keys.

During migration, record the exact values each client receives. Mapper configs or subject mechanisms can make client-facing identifiers differ from Keycloak's internal user ID.

Even when keeping the same user ID, changing realm, hostname, or issuer config can alter application-facing identity. Therefore, "keep user ID unchanged" is insufficient to guarantee applications keep recognizing the same person.

If `iss` or `sub` must change, applications need a controlled link-key migration plan. Never transfer account data simply because a new token carries the same email as an old one.

### 11.2. SAML: Inspect NameID Type and Linking Context

SAML applications may use persistent NameID, email, or another attribute to link accounts. Transient NameID is not a durable identifier to persist long term.

Check each service provider's config: which value is used, whether it changes if IdP or client configs change, and how application data migrates if that value changes.

Do not conclude that because SAML login succeeds, the old account linked properly. An application with auto-provisioning might silently create a second profile.

### 11.3. Existing Tokens and Sessions

Changing federation links does not rewrite contents of already-issued tokens. Application sessions may also retain old info.

In migrations carrying risks of misassignment or major permission shifts, decide how to handle sessions and tokens per actual system capabilities. Testing with a fresh login is necessary to confirm the new auth path, while existing sessions still require policy handling.

## 12. Post-Remediation Test Matrix

| Test | Outcome to Prove |
|---|---|
| Change email on same source object | Attribute updates, not reassigned to someone else |
| Change username | Remains the expected account; no unintended duplicate records |
| Change DN within supported scope | Provider recognizes same source and accesses new location |
| Delete and recreate same name for new person | Does not inherit permissions or data from previous owner |
| Two providers share a username | Controlled behavior, wrong identity not selected |
| Two people share an email | No auto-merge or account-takeover path |
| MFA and external links | Only valid credentials and links of the true owner apply |
| Roles and groups | Permissions meet current policy, not blindly accumulated |
| OIDC | `iss` and `sub` match plan; app data remains tied to right person |
| SAML | SP-side NameID or link key preserved or migrated per plan |
| Old sessions and old tokens | Handled per cutover and access-revocation requirements |
| Recovery plan | Able to return to a consistent state within committed window |

Negative tests are especially valuable: logging in from the new source must never view another account's data; duplicate emails must never grant someone else's credentials or permissions.

Do not rely solely on before-and-after user counts as success criteria. Swapping two accounts with each other leaves the total count completely unchanged.

## 13. Practices to Avoid

### Auto-Linking by Email

A verified email from one source is a useful signal inside the right trust model, yet it does not solve recycled mailboxes, shared mailboxes, or sources with differing assurance levels. Auto-linking rules require dedicated trust and lifecycle design; never use them as a default collision fix.

### Changing UUID Attribute Directly and Running Full Sync

Full sync is not a tool to infer old–new links automatically. Changing how identifiers are read can break matches on existing records, raising errors or creating unintended data.

### Deleting the Less-Used Account to Silence Errors

That account may still be the key an application uses to attach data. Assess impact and migration paths before deleting.

### Copying All Permissions from Both Accounts into One

Unioning permissions can create privilege combinations never approved for either account. Permissions must be re-evaluated against current roles and separation-of-duties policies.

### Directly Editing the Database to Alter Links

A single link field does not represent an account's full state. Unsupported edits can break invariants, complicate upgrades, and hinder recovery. Use supported methods verified in your real environment.

### Believing Reordering Providers Completes Migration

Lookup order and already-imported links are two separate matters. Check existing users, new logins, mappers, and application data after changes.

## 14. Case Study Exercise

An enterprise has two Active Directories undergoing consolidation. Both contain username `minh.nguyen`, yet one record is a current employee while the other is a contractor whose contract ended. Both accounts currently hold the same email due to uncleaned legacy data. Keycloak already contains an imported account from the contractor source tied to application access history.

Propose a handling plan covering:

1. Evidence to collect to determine whether the two accounts belong to the same person.
2. Why auto-linking by username or email is prohibited.
3. Criteria for choosing which Keycloak account to keep if evidence confirms the same person.
4. How to verify the old source ID, new source ID, and federation link.
5. Which roles, groups, MFA, and sessions must be reviewed instead of copied verbatim.
6. How to verify `iss` and `sub` or SAML link keys across applications.
7. Remediation if they turn out to be two different people.
8. Acceptance criteria and recovery readiness before retiring the old source.

A strong proposal ensures accurate person-to-account linkage before optimizing login convenience. Eliminating collision error messages is merely a technical symptom; the goal is ensuring identity, data, and access belong together to the true principal after the change.