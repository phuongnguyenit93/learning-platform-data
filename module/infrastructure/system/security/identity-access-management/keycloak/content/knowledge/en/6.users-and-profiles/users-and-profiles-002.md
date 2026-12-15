# Username, Email, Subject, and Immutable Identifiers

A user may change their login name, change their email address, or add another identity provider. If an application uses email as the data ownership key, those ordinary changes can cause users to lose their profile, receive someone else's data by mistake, or have accounts merged unintentionally.

This lesson belongs to the **Users and Profiles** chapter, distinguishing data used for input and display from identifiers used for long-term linking. Examples focus on Keycloak and OIDC, though the identity management principles apply to applications on any platform.

## 1. Learning Outcomes

After this lesson, learners can:

- Distinguish username, email, internal user ID, and the `sub` claim.
- Use the `(issuer, subject)` pair in the proper OIDC context to link application accounts.
- Explain why even a verified email is not an immutable identifier.
- Distinguish stability within an account lifecycle from deleting and recreating or migrating systems.
- Design relationships between an application user and multiple external identities.
- Recognize the impact of pairwise subjects, brokering, and multiple realms.
- Verify that profile changes do not alter the owner of business data.

## 2. One Person, Many Types of Values

Suppose Lan has the following profile:

```text
Username: lan.nguyen
Email: lan.nguyen@example.test
Display name: Nguyễn Lan
Keycloak user ID: user-id-minh-hoa-01
OIDC issuer: https://sso.example.com/realms/acme
OIDC subject: subject-minh-hoa-01
```

These values are written differently in the example to emphasize their distinct roles. In a specific configuration, the user ID and `sub` might happen to match, but applications should not turn coincidence or a default configuration into an assumption for all tokens and all providers.

| Value | What Is It Used For? | Should It Serve as a Long-Term Link Key in All Cases? |
|---|---|---|
| Username | Login input, search, or display per policy | Not by default |
| Email | Contact, recovery, or login when permitted | No |
| Display name | UI presentation | No |
| Keycloak User ID | Identifies the user resource in an administrative context | Valid within the scope of the account and the system managing it |
| OIDC `sub` | Subject identifier published by the issuer for the client | Must be bound to the issuer and subject contract |
| Application user ID | Key for business data owned by the application | Typically used to keep internal data relationships stable |

Ask "within what scope is this value immutable?" before calling it an immutable ID.

## 3. Username Is an Account Name Governed by Realm Policy

Username is commonly used in input forms, search, and display. What is allowed to change depends on realm configuration, user profile, user source, and administrative method.

Keycloak includes related settings such as login with email, email as username, or edit username. These settings affect profile and login behavior; do not assume every realm shares the same rules. [Keycloak User and Profile Configuration](https://www.keycloak.org/docs/latest/server_admin/).

### 3.1. Allowing Email Login Does Not Make Email an Immutable ID

A screen may say "Username or email." That describes the values accepted to locate an account at login, not the key an application should use to store course progress.

Similarly, enabling "Email as username" binds the two fields together under realm rules. It does not guarantee the email address will exist forever or never be reassigned to someone else.

### 3.2. Editability Is Not Just a UI Toggle

A user from a federated source may be subject to read-only policies or synchronization from an external source. You must determine which system holds authority over the username and whether changes will be overwritten on the next sync.

The fact that a user does not see an edit username button does not prove the value never changes: administrators, federated sources, or migrations can alter it depending on permissions and configuration.

If the business requires an unchanging code, explicitly define that identifier and its lifecycle rather than relying on the UI currently locking the username field.

## 4. Email Is Contact Information with a Lifecycle

An email address can:

- Be changed by the user after switching jobs or changing contact needs.
- Be reclaimed by an organization and reissued to another employee.
- Be shared among multiple people under a functional mailbox model.
- Appear across multiple realms or multiple providers.
- Be updated in an external identity source and synchronized back.

Even if a realm currently enforces unique emails, that is a constraint at the realm's scope and point in time—not a global guarantee that the string always belongs to one human being.

### 4.1. What Does `email_verified` Prove?

A verified email indicates that a verification process for access to that address was satisfied according to the issuing source's policy. It does not prove:

```text
This address will never change.
This address will never be reused.
Every account across every provider with the same email is the same person.
That person has access to any given tenant.
```

The issuing source and email trust policy still matter. Do not use `email_verified=true` to bypass all risky account linking safeguards.

### 4.2. Changing Email Is a Sensitive Profile Operation

Email can be tied to account recovery and receiving security actions. Changing an email requires an appropriate workflow, such as re-authentication and verifying the new address per policy.

Keycloak provides an email update flow with corresponding configuration requirements; exact behavior depends on the version and realm policy. [Updating Email in Keycloak](https://www.keycloak.org/docs/latest/server_admin/).

No matter how strong the email change workflow is, the application should preserve the account's data relationships if the verified stable identity has not changed.

## 5. OIDC Subject and Issuer

In OIDC, `sub` is the Subject Identifier. The specification requires it to be locally unique and never reassigned within the issuer's scope under the published subject contract. The pair of `iss` and `sub` is the stable foundation clients rely on to identify a user; claims like email or preferred username do not carry the same guarantee. [OIDC Core: Claim Stability and Uniqueness](https://openid.net/specs/openid-connect-core-1_0.html#ClaimStability).

### 5.1. Why Is the Issuer Also Needed?

Two realms can return the same illustrative subject string:

```text
(https://sso.example.com/realms/acme, subject-123)
(https://sso.example.com/realms/partners, subject-123)
```

These are two distinct identity keys. If an application only stores `subject-123`, it could mistakenly merge people from two different scopes.

Two different hostnames are also not automatically considered the same issuer just because they point to the same server. Changing an issuer is a contract change that must be handled in a migration plan.

### 5.2. Claims Are Trusted Only After Protocol Verification

Do not read JSON from an arbitrary JWT and use `iss` and `sub` to log a user in. Before constructing a principal, you must validate the response or token for its intended purpose: trusted source, signature, audience, timestamps, and constraints of the respective flow.

The identifier pair is meaningful only when extracted from a valid authentication result, not because a request self-asserts those two strings.

Conceptual example:

```text
principal = verify_OIDC_result(response, trusted_client_config)
identity_key = (principal.issuer, principal.subject)
app_user = lookup_link(identity_key)
```

Do not replace a verified `principal` with client-supplied headers like `X-User-Email` or `X-User-Id`, unless the system has an explicit authentication contract between components and enforces that contract completely.

### 5.3. Treat as Opaque Strings Rather Than Parsing Meaning

Do not assume `sub` is always a UUID or always contains an employee ID. Do not split the string on `-` to infer tenant, user type, or permissions.

Do not lowercase `sub` or truncate it to fit a poorly designed database column. Subject and issuer strings must be compared according to protocol rules, not username search habits.

If integrating another provider or changing mappers, the subject format may differ. Choose a data type capable of storing the full supported range instead of forcing every external ID into a UUID column.

## 6. Keycloak User ID Does Not Equal Every `sub` Claim

The Admin Console and Admin REST API use an internal ID to reference the exact user resource. For example, administrative paths contain `{user-id}`; that parameter is not the username and is not guaranteed by default to be a customized subject seen by a client.

In many standard configurations, tokens may use an identifier tied to the Keycloak user. However, the actual contract still depends on token type, client scopes, and protocol mappers. Therefore:

- Applications consuming OIDC should follow the configured OIDC contract.
- User administration tools should use the ID from the confirmed administrative resource.
- Do not take an arbitrary `sub` to call user admin APIs assuming it is always the internal user ID.
- If mapping is needed for operations, design a relationship with clear sourcing and access controls.

### 6.1. Pairwise Subjects

OIDC defines a pairwise subject model to limit arbitrary user correlation across clients or groups of clients by sector. Thus, the same user may be seen by different clients under different subjects depending on configuration.

Keycloak provides a pairwise subject mapper with associated sector and salt settings. Changing parameters involved in computing the subject can change the identifier a client receives, so it must be managed as an integration change. [Keycloak Pairwise Subject Mapper](https://www.keycloak.org/admin-api/protocol-mappers).

Conceptual example:

```text
Same Keycloak user
    → client A / sector A: sub-A
    → client B / sector B: sub-B
```

Do not infer these are two different humans; nor should you merge them simply by probing emails across the two clients. Sharing identity across applications requires an intentional contract.

### 6.2. ID Token, Access Token, and Service Accounts

The ID token describes the subject in an OIDC authentication relationship with a client. The access token is used with a resource server and has its own authorization context. Mapper configurations can affect which claims are published in each token type.

An access token can also represent a service account rather than an interactive human user. Therefore, do not assume every `sub` at an API is a learner with a human profile.

Resource servers must know the token contract they accept and distinguish principal types when business logic requires it. Do not grant human-only operations solely because a `sub` claim is present.

## 7. What Makes an "Immutable Identifier" in an Application?

A useful stable identifier requires lifecycle rules:

1. Issued to the right principal within a defined scope.
2. Does not change when ordinary profile attributes are edited.
3. Never reassigned to another principal after the old account ends.
4. Has clear handling during system migrations, account merges, or splits.
5. Carries no permission semantics inferred by the application from string formatting.

Immutability is a contract and governance process, not merely choosing a UUID data type.

### 7.1. Employee ID or Customer ID

A business identifier can be very useful, but you must know its authoritative source, uniqueness scope, and reuse rules. For instance, an `employeeNumber` unique within one company is not necessarily unique across all companies in a multi-tenant platform.

Do not allow users to edit attributes that determine data ownership. A custom attribute named `immutableId` does not become immutable if arbitrary writes to it are still permitted.

### 7.2. Separating Application ID from External Identities

An application can use its own internal ID to own business data, and store links from externally verified identities to that ID.

```mermaid
flowchart LR
    A[Issuer A + Subject A] --> U[App user ID]
    B[Issuer B + Subject B validly linked] --> U
    U --> C[Course progress]
    U --> D[Submissions]
    U --> E[Memberships and business permissions]
```

This way, changing an email does not require updating every foreign key. Adding a login method can add an identity relationship, though it must still go through a verified linking workflow.

## 8. Illustrative Storage Model

PostgreSQL example, simplified to show relationships:

```sql
CREATE TABLE app_user (
    app_user_id uuid PRIMARY KEY,
    display_name text,
    contact_email text
);

CREATE TABLE external_identity (
    issuer text COLLATE "C" NOT NULL,
    subject text COLLATE "C" NOT NULL,
    app_user_id uuid NOT NULL REFERENCES app_user(app_user_id),
    PRIMARY KEY (issuer, subject)
);
```

Meaning:

- `app_user_id` is owned by the application and serves as the key for business data.
- An issuer/subject pair links to only one app user in this model.
- One app user can have multiple identity pairs if the workflow permits.
- Email sits in contact data and is not an automatic account-merging key.
- Identifier comparison must preserve string sensitivity; for example, using a specific collation avoids unintended case-insensitive matching.

This is not yet a complete production schema. Link status fields, timestamps, verification sources, history, and deletion policies must be designed for actual requirements.

### 8.1. Preventing Duplicate Creation on Concurrent Logins

Two initial requests for the same identity may arrive close together. An unprotected "check if absent then create" pattern can produce two application profiles.

A unique constraint on the identity key paired with transactions or proper conflict handling keeps the relationship consistent. After a conflict, read back the existing link per workflow; do not create a fallback profile based on email.

### 8.2. Do Not Substitute DB Schema for Authentication

A `(issuer, subject)` constraint does not prove a request is authenticated. Application code must write or use the link only after verifying the principal and satisfying account creation/linking policies.

Likewise, knowing an `app_user_id` is not sufficient to read that account's data. An ID is an identifier, not a credential or access permission.

## 9. Tracing an Email and Username Change

Before the change, illustrative claims for a user:

```json
{
  "iss": "https://sso.example.com/realms/acme",
  "sub": "subject-minh-hoa-01",
  "preferred_username": "lan.nguyen",
  "email": "lan.nguyen@example.test"
}
```

After updating the profile via an authorized workflow, a new token might show:

```json
{
  "iss": "https://sso.example.com/realms/acme",
  "sub": "subject-minh-hoa-01",
  "preferred_username": "lan.tran",
  "email": "lan.tran@example.test"
}
```

This is illustrative data, not a complete token or verified evidence.

In the example's intended design, the application finds the same `(iss, sub)` and thus still uses the same `app_user_id`. Display name and email can update per the chosen source, while course progress remains attached to the existing account.

### 9.1. Old Tokens Do Not Mutate Automatically

Tokens issued prior to the edit may still contain the old username or email during their lifetime. Applications need profile freshness rules rather than expecting already-issued JWTs to be rewritten.

If using tokens or caches to display profiles, design when data is refreshed and how staleness is handled. Do not let temporary email differences between old and new tokens cause two application accounts to be created.

### 9.2. Do Not Test by Deleting and Recreating

Editing the profile of the same user differs from deleting a user and creating a new user with the same username/email. The new account usually gets a new identifier; that does not prove profile updates change IDs.

When restoring or recreating, treat it as a separate lifecycle event and handle data linking authoritatively.

## 10. Brokering and Account Linking

When Keycloak acts as an identity broker, there are at least two layers of identifiers:

```text
Issuer/subject at external IdP
          ↓ verified broker relationship
User in Keycloak realm
          ↓ issuer/subject published by Keycloak to client
Application account
```

Applications integrating with Keycloak typically trust the verified Keycloak identity rather than accepting every claim from an external IdP directly as an independent authoritative source.

If a user changes their email at the external IdP, the broker link should be handled according to the designed external identifier and provider rules. Do not treat the new email as a brand-new application account while the identity link remains valid.

### 10.1. Do Not Auto-Link by Matching Email

Suppose an application account has Lan's email. Another provider returns the same email while allowing registrants to enter arbitrary addresses. Automatically merging by email can attach an untrusted identity to an existing account.

Linking must prove control over the relevant account through a trusted workflow. Keycloak warns about the risks of automatic account linking in environments where users can freely register usernames/emails. [Keycloak Identity Linking Flows](https://www.keycloak.org/docs/latest/server_admin/).

### 10.2. Two Real Accounts Belonging to the Same Person

Even when the same person controls two accounts, merging business data remains a separate decision. You must consider memberships, invoices, permissions, progress, and corresponding history.

Do not merge automatically just because a user says "both of these are my emails." Authentication linking workflows and data merging workflows require appropriate scope and evidence.

## 11. Multiple Realms, Tenants, and Membership

An issuer/subject pair identifies an OIDC identity within the published context. It does not by itself prove which tenants that person may enter or what actions they may perform.

One user may hold memberships across multiple organizations; each membership has its own status and permissions. Email domains may assist with routing or onboarding policies, but should not be the sole source deciding permission to read tenant data.

Analytical model:

```text
Verified identity → App user
App user + tenant → Valid membership
Membership + action + resource → Authorization decision
```

Do not encode roles into the subject string and parse it to grant permissions. Claims and memberships used in authorization must be checked against policies, scopes, and authoritative sources.

If two realms represent the same employee under two different contracts, the application must not strip the issuer to join them. Merging requires a governed mapping process.

## 12. Migrations and Identity Contract Changes

Changes that require planning:

| Change | Risk to Linking |
|---|---|
| Changing hostname or realm name alters issuer | The identity pair used by the application changes |
| Deleting and recreating a user | Subject/user ID may become a new value |
| Changing pairwise mapper, salt, or sector | Client may receive a different subject |
| Switching user provider/source | Source identifier and relationships may change |
| Import/export or restore | Must verify identity data is actually preserved |
| Account merge/split | Data ownership needs explicit decisions |

A migration procedure should include:

1. A list of old and new keys verified against an authoritative source.
2. Rules defining which app user each identity maps to.
3. Checks for collisions, reuse, or mapping multiple people to one account.
4. Cutover timing, execution permissions, and audit trail of changes.
5. Verification against representative accounts and business data.
6. Rollback/remediation plans that do not silently merge or lose data.

Do not run a blanket foreign-key update by email just to make migration faster. Without reliable mappings, build a proper verification workflow instead of guessing.

### 12.1. Deleting a Realm and Recreating with the Same URL

An issuer URL that looks identical to the old one does not guarantee old identity state was restored. You must inspect actual IDs, keys, user data, and issuance policies.

Applications need to verify the new principals and contract, not treat a familiar URL as proof that all DB links remain accurate.

### 12.2. Keeping Identifiers Does Not Guarantee Keeping Permissions

Even when identity pairs survive a migration, roles/groups, memberships, or policies may change. Testing account recognition and testing authorization are two tasks that must be done separately.

## 13. Lab Exercise: Prove Profile Changes, Data Owner Stays the Same

Use a synthetic realm and user. You need a test client with a proper OIDC flow to receive a verified principal; there is no need to share real tokens in your report.

### Step 1: Record Initial Data

Record:

```text
Realm and issuer:
User ID observed via admin:
Subject received by client:
Username:
Email:
Linked App user ID:
A test business resource owned by that app user:
```

Do not assume user ID and subject are equal; check against actual configuration.

### Step 2: Change Profile per Policy

If the realm permits, change the username or email of the **same user** via an appropriate journey. For read-only user sources, note the limitation and use a local lab user prepared for testing.

If changing email requires verification, complete it using a sandbox or controlled lab mailbox. Do not manually mark everything verified just to skip the check.

### Step 3: Receive New Results

Perform an authentication round or appropriate mechanism to obtain fresh data. Cross-check:

- Do issuer and subject still follow the expected stable contract?
- Have username/email updated in the new data?
- Does the App user ID still point to the original account?
- Does the test business resource still have the right owner?

If the subject changed, investigate the mapper, client, user source, and lifecycle operations performed. Do not manually patch the link key by email to hide unexpected results.

### Step 4: Test Isolation

Within lab scope:

- Compare the same email appearing under two separately prepared issuers; do not auto-merge accounts.
- Delete and recreate a separate test user, observing that this starts a new account lifecycle.
- If a pairwise test client is available, compare subjects across clients per the chosen contract.
- Verify that knowing someone else's ID is not sufficient to access their data.

Do not enable pairwise or alter mappers on a production-in-use client solely for an observation test.

## 14. Design Anti-Patterns to Fix

| Sign | Possible Consequence | Remedy |
|---|---|---|
| Progress table uses email as user key | Email change loses or misroutes data | Use app user ID and explicit identity linking |
| Drop issuer because all users "come from Keycloak" | Accidentally merges multiple realms/providers | Preserve issuer scope |
| Force every subject to UUID | Fails to accept valid subjects in other formats | Store strings per contract |
| Lowercase subjects | Alters identifiers | Preserve protocol-exact comparison |
| Merge immediately on matching email | Mislinking or account takeover | Workflow proving account control |
| Trust unverified JWT payload | Callers self-assert identities | Verify before creating principal |
| Use user ID as access permission | Data exposure by knowing/guessing IDs | Authorize per resource |
| Recreate account to edit profile | New subject and broken links | Update the existing object or migrate systematically |
| Allow arbitrary edits to link codes | Transfers data ownership | Restrict writes and manage lifecycle |

## 15. Connection to SAML and Non-OIDC Sources

In SAML, applications may receive `NameID` in different formats and scopes, such as persistent, transient, or email-based formats. Do not blindly apply OIDC `sub` assumptions to every `NameID`.

You must identify the issuing provider/entity, format, recipient scope, and stability commitments in the SAML contract. A transient `NameID` is not suitable as a default long-term link key in the way an agreed persistent identifier is.

The general principle remains: know the authoritative source, uniqueness scope, and lifecycle. A value that looks like an email or UUID does not by itself define its security meaning.

## 16. Self-Check Questions

1. Is a field locked on the UI sufficient to be called an immutable identifier?
2. Does enabling email login change how accounts are looked up, or does it guarantee emails last forever?
3. What guarantees does `email_verified=true` still lack for automatically merging accounts?
4. Why must an OIDC key include both issuer and subject?
5. When might the user ID in Admin REST and the subject a client receives not be the same string?
6. How do pairwise subjects affect joining data between two clients?
7. Why should the schema separate app user ID from external identity links?
8. After an email change, do claims in old tokens update automatically?
9. When migrating realms or changing mappers, what must be verified before keeping old data links?
10. Why are identifying a user and authorizing a user to perform an action two distinct decisions?

Profile data helps humans use an account; stable identifiers help systems maintain proper ownership. Designing these two roles clearly allows usernames, emails, and login methods to change while keeping data, account links, and access rights under control.