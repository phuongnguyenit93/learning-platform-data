# Subject identifier

## 1. Why understand subject identifiers?

In the **OpenID Connect** chapter of module **SECURITY_TOKEN_SECURITY_FUNDAMENTALS**, the **subject identifier** is the foundation telling an application **which user was authenticated by the OpenID Provider**, and enabling it to link that user to an internal account per policy. In OpenID Connect (OIDC), the subject identifier is represented by the **`sub`** claim.

Suppose Alice signs into **Shop Web** via an **OpenID Provider (OP)** at `https://login.example.com`. After Authorization Code flow, Shop Web receives a verified **ID token**:

~~~json
{
  "iss": "https://login.example.com",
  "sub": "usr_7Jx3qA2",
  "aud": "shop-web",
  "iat": 1893492000,
  "exp": 1893492300
}
~~~

This is only an **illustrative payload**, not a signed JWT. In a real application, Shop Web must validate the token per the OIDC specification before trusting any claim.

The `sub` claim answers the question:

> **Within the scope of the verified issuer, which subject is this?**

It **does not answer by itself**:

- What email, display name, admin role, or tenant Alice belongs to?
- Whether Alice has permission to view `order-721`?
- Whether the ID token can be used as an access token to call Orders API?
- Whether `sub` at another issuer refers to the same user?

To avoid identity confusion and trust-boundary errors, applications should identify an external identity by the **`(iss, sub)`** pair, not merely a `sub` string or an email.

### 1.1. Learning objectives

After this lesson, you will be able to:

1. Read and accurately explain the semantics, uniqueness scope, and stability of the `sub` claim.
2. Understand why **`(iss, sub)`** is the key for linking external identities and why `sub` must never be assumed to be an email, username, or permission.
3. Distinguish the two subject identifier types in OIDC: **`public`** and **`pairwise`**.
4. Understand **Sector Identifiers**, `sector_identifier_uri`, their relation to redirect URIs, and their privacy impact.
5. Match `sub` between the **ID token** and **UserInfo response**, handling token substitution and issuer mix-up.
6. Design internal user mapping, account linking, issuer/sector migrations, multi-tenancy, and safe data syncing.
7. Write tests and Java/Spring Security/SQL examples that avoid mis-merging accounts or granting excessive permissions.

## 2. Standard semantics of `sub` in OIDC

Per **OpenID Connect Core 1.0**, `sub` is the *Subject Identifier*: a **locally unique identifier within the Issuer's scope** for the End-User that **is never reassigned to another user**. It is a **required** claim in an OIDC ID token.

Key properties:

| Property | What you must know |
|---|---|
| Claim name | `sub`, lowercase strictly per spec |
| Data type | **String**, not an integer |
| Uniqueness scope | Within the **issuer** and OP's subject type/sector mechanism |
| Case sensitivity | **Yes**: `Alice-7` differs from `alice-7` |
| Length | Per OIDC Core, **must not exceed 255 ASCII characters** |
| Reassignment to another user | **Never** within its corresponding identification scope |
| Personal identifier nature | **Not necessarily** an email, real name, or phone number |
| Secret nature | **Not a password/token**; still potentially identity-correlating data needing protection |
| Used as permission | **No**; separate authorization checks are required |

Correct application-level example:

~~~text
issuer = https://login.example.com
subject = usr_7Jx3qA2

External identity key:
  (https://login.example.com, usr_7Jx3qA2)
~~~

Examples you must not assume:

~~~text
sub = alice@example.com  => email is always valid/immutable
sub = 000123             => safe to parse as number 123
sub = admin              => role=ADMIN
sub = usr_7Jx3qA2       => same user at every issuer
~~~

### 2.1. `sub` is an opaque identifier to the client

Clients should treat the subject string as an **opaque value**: store it, compare it exact-match, and avoid inferring internal structure. Even if the issuer currently emits `usr_1234`, one day it may emit long random strings or pairwise subjects.

Do not do:

~~~java
// WRONG: treating subject as numeric can strip leading zeros and fail type checks.
long userId = Long.parseLong(sub);

// WRONG: inferring role/tenant from subject prefix without a contract.
boolean isAdmin = sub.startsWith("admin_");

// WRONG: arbitrarily normalizing subject can merge two distinct identities.
String normalizedSub = sub.toLowerCase();
~~~

Never trim, lowercase, URL-decode, Unicode-normalize, or truncate `sub` before comparing without a controlled contract; the safe approach is **comparing the exact string returned by the verified issuer**.

### 2.2. `sub` does not carry the same meaning across issuers

Two independent OPs can both issue:

~~~json
{"iss":"https://login.company-a.example","sub":"12345"}
~~~

and:

~~~json
{"iss":"https://login.partner-b.example","sub":"12345"}
~~~

These two pairs are **two distinct external identities**. If an application stores only `sub=12345`, Alice from OP A could be mistakenly mapped to Bob's account from OP B.

**The minimum OIDC-level identity key is `issuer + subject`**, alongside completed token checks. Additional attributes like tenant/organization/client registration may be needed for app policy, yet never replace issuer binding.

### 2.3. `sub` is not an access permission

Suppose Shop Web verifies the ID token and creates a session for Alice:

~~~text
iss = https://login.example.com
sub = usr_7Jx3qA2
local_user_id = 42
~~~

When Alice calls:

~~~http
GET /api/orders/order-999 HTTP/1.1
Host: orders.example.com
Authorization: Bearer <ACCESS_TOKEN>
~~~

Orders API must still verify the access token has the right **issuer, audience, timestamps, scope/token type**, and that Alice is permitted to access **order-999**. `sub` or a valid login session does not automatically allow reading all orders.

## 3. ID token, access token, and UserInfo: all carry `sub`, yet serve different roles

OIDC builds on OAuth 2.0, yet **client identity authentication** and **resource access authorization** are two distinct goals:

| Component | Primary consumer | Role of `sub` |
|---|---|---|
| **ID token** | OIDC client/Relying Party (RP) | Asserts the End-User subject authenticated by OP for client |
| **UserInfo response** | OIDC client calling UserInfo endpoint | Supplies End-User claims, requiring `sub` for correlation |
| **OAuth access token** | Resource Server such as Orders API | May carry subject per token profile; it is an **API credential**, not an ID token |
| **Refresh token** | Client sent to AS/token endpoint | Requests new access tokens per grant; not a user object ID |
| **Authorization code** | Client exchanged at token endpoint | Not a subject identifier |

Never use an ID token to call Orders API just because the JWT contains `sub` and a valid signature. The ID token's **audience is the client**, whereas an access token must satisfy the resource server's audience/token profile.

### 3.1. Minimum ID token checks

Example payload:

~~~json
{
  "iss": "https://login.example.com",
  "sub": "usr_7Jx3qA2",
  "aud": "shop-web",
  "exp": 1893492300,
  "iat": 1893492000,
  "nonce": "example-random-nonce"
}
~~~

An OIDC client must verify per profile:

1. Signature/algorithm and keys of a **trusted issuer**, or corresponding ID token protection mechanism.
2. `iss` matches exactly the issuer configured/selected for the authorization request.
3. `aud` contains the right client ID; check `azp` when required by OIDC Core conditions.
4. `exp`, `iat`, and other time conditions are enforced properly.
5. `nonce` matches when the client sent a nonce or profile requires it.
6. `sub` is present, complies with protocol format/limits, and comes from a **verified token**.
7. The authorization response was bound to a valid request/session via state/issuer/PKCE per the flow used.

**Never treat Base64-decoding a JWT payload as proof of authentication.** In OIDC, read `sub` only after the token and login context pass mandatory verification.

### 3.2. UserInfo response must have `sub` matching the ID token

After verifying the ID token, the client can use an **appropriate access token** to call the OP's UserInfo endpoint:

~~~http
GET /userinfo HTTP/1.1
Host: login.example.com
Authorization: Bearer <ACCESS_TOKEN_FOR_USERINFO>
Accept: application/json
~~~

Example response:

~~~json
{
  "sub": "usr_7Jx3qA2",
  "name": "Alice Nguyen",
  "preferred_username": "alice",
  "email": "alice@example.com",
  "email_verified": true
}
~~~

**OIDC Core requires `sub` in the UserInfo response, and the client must verify that `sub` matches the ID token's `sub` exactly** before using other claims. If they do not match, the **UserInfo response must not be used** to update or sign in the user.

~~~text
Verified ID token:
    sub = usr_7Jx3qA2

UserInfo response:
    sub = usr_9Wrong

Decision:
    REJECT UserInfo data
    do not write name/email/role to the current account
~~~

This catches mixed responses or an access token belonging to the wrong subject. Checking `sub` does not replace TLS, access token protection, UserInfo signature/verification when profile requires, or OP issuer binding.

### 3.3. What when UserInfo is not called?

An OIDC client **is not required to call the UserInfo endpoint** for every login. A verified ID token already provides the `sub` needed to identify the End-User; many apps use issuer/sub alone to establish external identity. UserInfo is a supplementary claim source requiring proper scope and policy.

Never call UserInfo just to grab an email while ignoring `sub`. Whenever it is called, match `sub` per the standard.

## 4. Two subject identifier types: public and pairwise

OpenID Connect supports two key subject identifier types:

- **`public`**: the OP supplies a consistent subject identifier for the same End-User across clients of the OP.
- **`pairwise`**: the OP supplies a subject identifier scoped by **Sector Identifier** to reduce the ability of applications in different sectors to correlate the same End-User's activity.

The difference affects **privacy, account mapping, and multi-app integration**. It does not alter the core semantics: `sub` must still be evaluated within the issuer's context and never reassigned arbitrarily.

### 4.1. Public subject identifier

Illustration:

| Issuer | Client | `sub` issued to Alice |
|---|---|---|
| `https://login.example.com` | Shop Web | `usr-alice-83` |
| `https://login.example.com` | Shop Mobile | `usr-alice-83` |
| `https://login.example.com` | Helpdesk Portal | `usr-alice-83` |

With **public subjects**, clients see the same subject string for Alice within one OP. This simplifies an ecosystem of apps inside one organization, yet enables **correlating data across clients** if they share data.

A public `sub` **is not automatically public in the sense of being safe to post online**. The term `public` refers to sharing a consistent identifier across clients, not exempting personal data protection and access control.

### 4.2. Pairwise subject identifier

With pairwise subjects, the OP computes or maps `sub` from **internal subject + Sector Identifier**. Suppose Alice signs in:

| Issuer | Sector | Subject issued to Alice |
|---|---|---|
| `https://login.example.com` | `shop.example.com` | `pws_Ku91X7` |
| `https://login.example.com` | `helpdesk.example.net` | `pws_4hB02Z` |
| `https://login.example.com` | `billing.example.org` | `pws_M5aa92` |

These values are illustrative, not an official algorithm. Apps in **different sectors** cannot simply join records on `sub` to track Alice across clients without authorization.

An OP can generate pairwise subjects via a **cryptographic derivation function using a secret/salt** or a **private mapping table**. If using a derivation function, inputs must be unambiguously framed/delimited with protected keys and salts; never merely concatenate email and domain, run an unkeyed SHA-256 hash, and call it privacy.

### 4.3. Pairwise does not always mean different for every client

If multiple clients share the same **Sector Identifier** per OIDC rules, the OP may issue a consistent subject identifier within that sector. The goal is **isolating across sectors**, not guaranteeing every `client_id` always gets a unique string.

Therefore:

- Never use pairwise `sub` to conclude two logins in different sectors are **two different people**.
- Never use public `sub` to conclude data may be shared across clients without policy.
- Never infer same-person across two sectors by comparing `sub` directly; require a justified, authorized linking mechanism.

### 4.4. Choosing a subject type

| Context | Considerations |
|---|---|
| Multiple clients in one product needing consistent account mapping | Public or shared-sector pairwise depending on privacy policy |
| Multiple unrelated apps needing minimal correlation | Pairwise is usually appropriate |
| App relies on email to join users | Must fix identity model; email does not replace `sub` |
| Client migrates issuer or sector | Needs proactive migration/linking plan |
| AS/OP supports both types | Client registration and discovery metadata govern actual type |

**Never change subject type in a live system without a data migration plan.** Switching public to pairwise can change users' `sub` values for certain clients, creating duplicate accounts or broken links if the app is unprepared.

## 5. Sector Identifier and `sector_identifier_uri`

In OIDC pairwise mode, the **Sector Identifier** is the boundary telling the OP which clients may share a subject identification group. Two easily confused concepts:

1. **Sector Identifier**: the sector identity the OP uses when generating pairwise subjects.
2. **`sector_identifier_uri`**: an HTTPS URI registered with the OP to identify the sector and publish a list of client redirect URIs.

### 5.1. When a client does not register `sector_identifier_uri`

Per OpenID Connect Core, with pairwise subjects and no `sector_identifier_uri`, the OP uses the **host component of the registered redirect URI** as the sector identifier. Example:

~~~text
redirect_uri:
    https://shop.example.com/oidc/callback

host:
    shop.example.com

sector identifier:
    shop.example.com
~~~

Do not use the full path `/oidc/callback` as the sector ID under this rule. Changing a path on the same host does not necessarily create a new sector, though redirect URIs must still be managed securely per client registration.

### 5.2. When multiple redirect hosts exist

If a client registers redirect URIs across **multiple hostnames** while using pairwise subjects, OIDC requires registering `sector_identifier_uri` per the relevant rules:

~~~text
Client registration:
  redirect_uris:
    https://shop.example.com/oidc/callback
    https://mobile-callback.example.net/oidc/callback

  sector_identifier_uri:
    https://accounts.example.com/oidc/sector.json
~~~

In the URI above, the host **`accounts.example.com`** serves as the sector identifier. The OP fetches the HTTPS file at the registered location, e.g.:

~~~json
[
  "https://shop.example.com/oidc/callback",
  "https://mobile-callback.example.net/oidc/callback"
]
~~~

The file holds a **JSON array of redirect URIs**; the OP must verify all registered redirect URIs are listed per OIDC rules before accepting registration. This example uses two hypothetical URIs and does not cover every OP's full dynamic registration requirements.

### 5.3. What `sector_identifier_uri` does not do

`sector_identifier_uri`:

- Is **not** a token endpoint or UserInfo endpoint.
- Is **not** an alternate redirect URI for authorization codes.
- Is **not** a URL receiving ID tokens or access tokens.
- Does **not** turn a hostname into proof Alice has permissions across every tenant.
- Is **not** a place for clients to send refresh tokens or secrets.
- Does **not** allow unauthorized account linking across organizations.

The OP must treat the registered URI as **SSRF-sensitive input**: enforce HTTPS and allowed hosts/destinations, block untrusted internal IPs/endpoints, prevent redirects into private networks, and enforce timeouts and payload size caps. Never let caller-supplied registration point to an internal metadata service for the OP to fetch unchecked.

### 5.4. How do changing redirect hosts or sector URIs affect `sub`?

Suppose a client initially uses pairwise with redirect host `shop.example.com`, then moves its callback to `login.shop-new.example` without maintaining the old sector identifier.

~~~text
Unchanged issuer:
    https://login.example.com

Before migration:
    sector = shop.example.com
    sub = pws_Ku91X7

After migration:
    sector = login.shop-new.example
    sub = pws_SectorChanged
~~~

**The same Alice can receive a different subject** because the sector changed. If the application creates a new user solely from the new `(iss, sub)` pair, Alice could see an empty account or lose links to prior data.

Solutions require advance planning:

1. Identify all affected client registrations and redirect hosts.
2. Consider keeping a **stable Sector Identifier** via a controlled `sector_identifier_uri` if supported by the OP and plan.
3. Verify subject stability in a staging environment with user fixtures.
4. If the subject must change, design a **migration mapping via a trusted admin channel or verified account linking**, never auto-joining by email.
5. Prepare rollback, login failure investigation, and account-takeover defenses.

Never assume changing `client_id`, redirect host, or OP vendor leaves subjects unaffected. Stability must be verified against the actual **issuer + sector + registration policy**.

### 5.5. Preserving stability without breaking privacy

An organization may want several internal apps to share a sector for consistent subjects. This directly impacts **correlation**. Only group clients into the same sector with valid justification, registration governance, and matching data policies.

Never merge sectors across independent partners just for user behavior analytics. With pairwise, security and privacy value stems from respecting boundaries between independent applications.

## 6. `sub` is not an email, username, phone number, or profile attribute

One of the most common account-mapping bugs is using email as the key instead of `(iss, sub)`.

### 6.1. A user can change email while keeping the same subject

~~~text
Login 1:
    iss   = https://login.example.com
    sub   = usr_7Jx3qA2
    email = alice@old.example

Login 2:
    iss   = https://login.example.com
    sub   = usr_7Jx3qA2
    email = alice@new.example

=> This can still be the exact same external identity.
~~~

If the system treats email as the primary key, the user could get a duplicate account or lose access to existing resources. When `sub` stays unchanged under the same issuer/sector and the ID token is valid, the application normally updates the **email attribute** per policy rather than creating a distinct identity.

### 6.2. Matching email does not prove the same external identity

~~~text
Issuer A:
    iss   = https://login.company-a.example
    sub   = A-001
    email = alice@example.com

Issuer B:
    iss   = https://login.partner-b.example
    sub   = B-998
    email = alice@example.com
~~~

Both records might belong to the same Alice, yet **this cannot be safely inferred from email alone**. Emails can:

- Change or transfer across organizational lifecycles.
- Be reassigned to someone else after account closure.
- Be verified by different issuers under unequal standards.
- Be shared mailboxes or aliases accessed by multiple people.
- Be normalized differently across OPs.

Even `email_verified=true` only indicates the OP verified the email claim via its own process at a specific time/condition; it **does not turn email into an immutable, globally unique identifier across all issuers**.

### 6.3. Which attribute serves which purpose?

| Attribute | Proper purpose | Use as external identity key? |
|---|---|---|
| `iss` + `sub` | Identify subject within verified OP | **Yes** |
| `email` | Contact, notifications, display | **No** |
| `email_verified` | Signal regarding email verification process | **No** |
| `preferred_username` | Mutable login/display name | **No** |
| `name` | User's name | **No** |
| `phone_number` | Mutable contact info | **No** |
| `sid` if present | OIDC session identifier per profile | **No** |
| `auth_time`, `acr`, `amr` | Authentication context/time and methods | **No** |
| `client_id`/`azp` | Identify client/authorized party per profile | **No** |
| Tenant/organization ID | Input for tenant policy once verified | Does not replace `(iss, sub)` |

**`sid` differs from `sub`:** the same Alice may hold multiple session IDs across devices; sessions rotate on login/logout, whereas subject identifies the End-User per issuer. Never use `sid` as a user primary key.

### 6.4. `sub` should not contain PII just for readability

An OP may pick a meaningless subject value, such as a random string, to minimize personal data disclosure. Clients should not demand `sub` equal an email or employee ID for debugging convenience.

For logs, prefer an **internal user ID** or managed event correlation ID with bounded retention. `sub` can still act as personal-activity-correlating data, especially for public subjects; never expose or share it arbitrarily.

## 7. Identifying internal users via the `(iss, sub)` pair

Applications typically maintain **an internal users table** holding permissions, orders, preferences, and business data, paired with **an external identities table** storing OP identifiers.

### 7.1. Suggested data model

~~~text
local_users
  id
  status
  created_at
  updated_at

external_identities
  id
  user_id             -> local_users.id
  issuer              -> verified iss
  subject             -> exact sub from OP
  source_registration -> client/connection if policy requires
  created_at
  last_seen_at

Unique identity key:
  (issuer, subject)  [within the defined subject namespace scope]
~~~

Conceptual SQL example:

~~~sql
CREATE TABLE local_users (
    id BIGINT PRIMARY KEY,
    status VARCHAR(32) NOT NULL,
    created_at TIMESTAMP NOT NULL
);

CREATE TABLE external_identities (
    id BIGINT PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES local_users(id),
    issuer VARCHAR(1024) NOT NULL,
    subject VARCHAR(255) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    last_seen_at TIMESTAMP,
    CONSTRAINT uq_external_identity UNIQUE (issuer, subject)
);
~~~

This SQL is illustrative and omits indexes, DB collations, transactions, and full lifecycles. **You must use case-sensitive collation/comparison** on `subject` (and exact configured identifier matching on `issuer`), otherwise two subjects `AbC` and `abc` could be treated as identical by the DB.

With pairwise subjects, an app may encounter multiple identifiers for the same End-User across sectors. If building a shared identity directory across multiple RPs, the namespace model must also account for **issuer + sector/client context per OP design**, rather than assuming subjects can be compared across sectors. Keying by `(iss, sub)` only makes sense after understanding the exact scope of `sub` values issued by the OP.

### 7.2. Secure login flow

~~~mermaid
flowchart TD
    A[Client completes OIDC Authorization Code + PKCE] --> B[Validate ID token and issuer]
    B --> C{iss, sub valid and belong to this request?}
    C -- No --> X[Reject login]
    C -- Yes --> D[Look up external identity by issuer + subject]
    D --> E{Already exists?}
    E -- Yes --> F[Load local user and check status]
    E -- No --> G{Policy permits creating user or linking?}
    G -- No --> Y[Reject / require onboarding]
    G -- Yes --> H[Create mapping safely inside transaction]
    H --> F
    F --> I[Apply tenant/policy and create app session]
~~~

Critical steps:

1. Accept `iss`/`sub` only from an **ID token verified by the OIDC library**, never from browser-supplied JSON bodies/cookies.
2. Use the `(iss, sub)` pair to look up the **external identity**.
3. If no mapping exists, apply **JIT provisioning, member invitation, or account linking** policy; never auto-merge by matching email.
4. Once a local user is found, verify **user status, tenant, organizational relationship, and access permissions**.
5. Create the internal app/login session per policy; never use raw ID tokens as unprotected session cookies.

### 7.3. Multi-tenancy and subject

In a multi-tenant SaaS, one external subject may have memberships across multiple tenants. If the user logs in with `sub=usr_7Jx3qA2`:

~~~text
external_identity:
    issuer = https://login.example.com
    sub = usr_7Jx3qA2
    local_user = 42

tenant_memberships:
    user 42 -> tenant A : viewer
    user 42 -> tenant B : none
~~~

`sub` identifies the subject, **not memberships or roles**. When calling an API for tenant B, the backend must verify membership and per-resource permissions, never granting access solely because the user authenticated at a trusted issuer.

In systems where each tenant has its own issuer, two issuers emitting the same `sub` must never be merged simply because the strings match.

### 7.4. Avoiding races during JIT provisioning

Two browser tabs might complete login simultaneously:

~~~text
Request A: finds no mapping for (iss, sub)
Request B: finds no mapping for (iss, sub)
Request A: creates local user 42
Request B: creates local user 43
=> Risk of creating two accounts for the same external identity.
~~~

Solution:

- Enforce a true **unique constraint** on the external identity key in the database.
- Create the mapping inside a transaction; handle unique violations by **re-reading the committed mapping**, avoiding creating unbounded duplicate users.
- Ensure no orphan local user records are left behind when a transaction fails.
- Never rely on distributed caches or pre-insert SELECTs as the sole synchronization mechanism.
- Ensure account linking also honors the unique constraint so one external identity cannot be claimed by two local users.

## 8. Account linking: one user can hold multiple external identities

Shop Web might let Alice log in through multiple providers:

~~~text
Local user 42
  |
  +-- (https://login.example.com, pws_Ku91X7)
  |
  +-- (https://accounts.partner.example, partner-user-445)
  |
  +-- (https://login.enterprise.example, employee-039)
~~~

Three `(iss, sub)` pairs may map to **one internal account** only when the application enforces a process proving the user is authorized to link those identities.

### 8.1. Never auto-link by matching email

Dangerous example:

~~~java
// WRONG: matching email is insufficient grounds to attach an external identity.
LocalUser user = users.findByEmail(oidcClaims.email());
externalIdentities.attach(user.id(), issuer, subject);
~~~

If a new issuer can emit an email matching an existing account (or an email changed owners), an attacker can attach themselves to the victim's account. Even if the OP supplies `email_verified=true`, that does not prove both identities share the same owner at all times across all providers.

**Rule:** email matching may serve as a **UI hint** inside a workflow with additional verification, never as an automatic operation granting access to an existing internal account.

### 8.2. Safe linking workflow

One design approach:

1. Alice logs into her **existing internal account** via a valid method.
2. Alice explicitly selects **Link another sign-in provider**.
3. The app creates a dedicated OIDC authorization request with **state, PKCE, and issuer binding**, optionally requiring reauthentication/step-up for this sensitive action.
4. On callback, the app validates the new ID token and obtains the `(iss2, sub2)` pair.
5. The app checks that the new external identity **is not already linked to another local user**.
6. The user confirms intent to link; the backend attaches `(iss2, sub2)` to the logged-in account inside a transaction.
7. Write a token-free audit log and update recovery/MFA policies as appropriate.

**Never** expose an API accepting JSON like:

~~~json
{
  "issuer": "https://login.partner.example",
  "subject": "partner-user-445",
  "target_local_user_id": 42
}
~~~

and blindly link records because the caller said so. The backend must derive `issuer` and `sub` from a **verified OIDC login**, verify permission to modify the local user's links, and defend against CSRF/session hijacking.

### 8.3. Unlinking and preventing account lockout

When a user removes an external identity:

- Require reauthentication for high-risk links and confirm the right connection.
- Verify the account retains **at least one allowed login or recovery method**.
- Do not delete business data just because one identity was unlinked unless policy dictates.
- Review active sessions and refresh tokens; unlinking a mapping does not automatically revoke all issued tokens.
- Keep audit trails and block re-claiming identities still bound to other accounts.

If an external identity is disabled or deleted at the OP, the app must also apply provisioning/deprovisioning status rules rather than allowing login forever just because the old `sub` exists.

### 8.4. Linking pairwise subjects across two sectors

Suppose the same Alice receives `pws_A` at Shop Web and `pws_B` at Helpdesk because the two clients sit in different sectors. Apps cannot link those two records by comparing `sub`.

If an enterprise has a legitimate business need to link them, use a process where:

- The user validly authenticates in both contexts, or
- An authorized administrative/identity provisioning channel provides clear evidence and auditing.

Inferring the same user via email or building a hidden tracking identifier can **defeat pairwise subjects' privacy goal**. Review data policies and linking authorization before implementation.

## 9. Subject identifier lifecycle: stability, deletion, and migration

`sub` is designed to be **stable and never reassigned to another End-User** under the OP's contract. That does not mean user-related data lasts forever or that every infrastructure change preserves strings.

### 9.1. Attributes change, subjects must not change arbitrarily

Routine changes like:

~~~text
preferred_username: alice -> alice.nguyen
email: alice@old.example -> alice@new.example
name: Alice N. -> Alice Nguyen
~~~

must not cause `sub` to change. If `sub` is computed directly from a mutable email, the OP risks violating subject stability expectations.

Applications should anchor permissions and business history to the **local user ID**, using `(iss, sub)` to locate the verified external identity.

### 9.2. Account deletion and never reassigning subjects

When Alice closes her account at the OP:

- The OP may stop authenticating or issuing tokens for that subject and handle data per policy.
- The old subject **must never be reassigned to another user** under OIDC constraints.
- Apps may retain tombstones or historical references per legal/policy needs so new users cannot inherit old data.
- Never assume that deleting a subject at the OP automatically revokes all offline JWT access tokens at RSs before `exp`.

Never reuse `(iss, sub)` to reopen a local account for a different person simply because the newcomer happens to get the old email.

### 9.3. Changing issuers or consolidating IdPs

Suppose an enterprise migrates from:

~~~text
iss = https://login-old.example.com
sub = employee-039
~~~

to:

~~~text
iss = https://identity-new.example.com
sub = 6b2a8f...
~~~

These are **two distinct external identity keys**, even if the new issuer preserves the subject string or registers the same email.

Safe migration plan:

1. Confirm new issuer, client registrations, redirect URIs, JWKS, and token profiles.
2. Build an **old identity → new identity mapping** via a trusted channel, such as protected provisioning feeds or reauthentication of both identities.
3. Migrate/register mappings inside transactions with one-to-one conflict checks.
4. Keep controlled rollback options and avoid auto-linking by email.
5. Monitor login failures, duplicate provisioning, and privilege escalation alerts.
6. Upon completion, remove trust for the old issuer per plan and handle unexpired tokens/sessions.

**Never** simply add the new issuer URL to a JWT allowlist and accept matching `sub` strings as old accounts. Mixing key/issuer validation and account mapping invites **issuer confusion or account takeover**.

### 9.4. Pairwise sector migration

Changing callback domains or `sector_identifier_uri` can alter pairwise subjects. Before switching:

- Create user fixtures and verify `sub` values before and after.
- Coordinate with the OP on keeping the sector stable if possible.
- If changes are unavoidable, use a **mapping supplied by the OP or a trusted account-linking flow**, never reverse-engineering the OP's subject hashing.
- Protect salts/keys used to derive pairwise subjects.
- Verify that account deletion and recovery never accidentally yield a subject colliding with another user.

If an OP serves multiple issuers or staging/production environments, never treat a staging subject as a production identity key unless policies and issuer bindings are explicitly designed for it.

## 10. Boundary between OIDC subject and API authorization

An app can be both an OIDC **Relying Party** and an OAuth **client**, while the resource server retains its own responsibilities. This is vital in token security.

### 10.1. Flow from login to API

~~~mermaid
sequenceDiagram
    actor A as Alice
    participant C as Shop Web / OIDC Client
    participant OP as OpenID Provider
    participant DB as Local User Database
    participant RS as Orders API
    A->>C: Sign in
    C->>OP: Authorization Code + PKCE
    OP-->>C: ID token + access token per grant
    C->>C: Verify ID token iss, sub, aud, exp, signature, nonce
    C->>DB: Find/create mapping (iss, sub) per policy
    DB-->>C: local_user_id = 42
    C->>RS: Authorization: Bearer <ACCESS_TOKEN>
    RS->>RS: Validate access token issuer, audience, scope, time
    RS->>RS: Authorize principal for specific order
    RS-->>C: 200 or 401/403 per conditions
~~~

When the access token is a profile-compliant JWT, the RS may read `sub` to know the AS-asserted principal. Yet **only the RS and issuance policy** define whether `sub` represents an End-User, workload, or actor in that grant.

### 10.2. `sub` in an OAuth access token is not always an OIDC End-User

With `client_credentials`, an access token may represent a **client/workload** with no logged-in Alice. Token profiles may use `sub` for the service principal or apply separate rules. Never assume every access token carrying `sub` is an OIDC End-User attachable to an email.

~~~text
Authorization Code + OIDC user:
    sub can represent an OP-authenticated End-User.

Client Credentials Grant:
    subject/principal can represent a workload/client.

Token exchange / delegated call:
    must distinguish subject, actor, and audience per profile.
~~~

If a system blindly maps `sub=service-orders` to an internal human user and applies Alice's permissions, it creates a **confused deputy**.

### 10.3. Distinguishing authentication and authorization

| Question | Proper control |
|---|---|
| Is this a trusted OIDC ID token for Shop Web? | Signature, issuer, audience, timestamps, nonce, profile |
| Which End-User at the OP is this? | **`(iss, sub)` from verified ID token** |
| Which internal user corresponds? | External identity mapping table and provisioning policy |
| Which tenant does the user belong to? | Application tenant membership/policy |
| May the access token call this API? | Token type, issuer, audience, expiry, and scope |
| May the user read order-999? | Authorization across principal, action, resource, tenant, and context |
| Did the user log in recently / with MFA? | `auth_time`, `acr`, `amr`/policy when supported, never just `sub` |

**A subject identifier is not a permission.** A stable `sub` makes mapping consistent, yet never proves the user may read every related record in the system.

## 11. Privacy protection and subject data governance

Although `sub` is not a password, it can act as a **persistent identifier**. A string logged across many systems can become a way to correlate user activity.

### 11.1. Minimal collection

- Store only `iss`, `sub`, linking metadata, and internal user ID actually needed for authentication/account mapping.
- Do not require email, name, or phone number unless needed by the business.
- Limit copying subjects into analytics, CDN logs, trace spans, and support exports.
- For public subjects, assess correlation risks when multiple clients share the same identifier.
- For pairwise, never build an unapproved master cross-sector tracking key lacking privacy justification.

### 11.2. Log metadata without exposing credentials

Do not log:

~~~text
Authorization: Bearer <ACCESS_TOKEN>
id_token=<SIGNED_ID_TOKEN>
refresh_token=<SECRET>
authorization_code=<CODE>
email=alice@example.com (if unnecessary)
~~~

Acceptable to log, per policy:

~~~text
traceId
issuerId
clientRegistrationId
localUserId (access-controlled)
authenticationDecision=ALLOW|DENY
mappingOperation=FOUND|CREATED|LINKED|REJECTED
reasonCategory=ISSUER_MISMATCH|SUB_MISMATCH|ACCOUNT_DISABLED
tenantId when needed for business and authorized
~~~

If correlation across logs is needed, use a **keyed HMAC** over the issuer/subject pair with fixed encoding rules and system-protected keys, rather than simple unsalted hashes susceptible to guessing. Even hashed, pseudonymous identifiers can still count as personal data; do not treat them as absolute anonymity.

### 11.3. OPs must not use sensitive data as predictable subjects

Pairwise subjects usually help curb linkability across sectors. An OP should not accidentally leak email, employee ID, or phone number directly inside a pairwise `sub`, since apps could still correlate identities regardless of the "pairwise" label.

If deriving from local identifier and sector, protect keys/salts, ensure stable collision-resistant algorithms, and maintain key-rotation/migration policies. Never emit public account IDs to all clients when policy requires pairwise isolation.

## 12. Java/Spring Security: reading subject from a verified OIDC principal

In Spring Security, an app using `oauth2Login` with OIDC receives an `OidcUser` after filters complete login and ID token validation. Never parse an untrusted JWT string inside a controller to extract the subject.

### 12.1. OIDC client configuration

Example `application.yml` for a web backend:

~~~yaml
spring:
  security:
    oauth2:
      client:
        registration:
          shop:
            provider: company
            client-id: shop-web
            client-secret: ${OAUTH_CLIENT_SECRET}
            client-authentication-method: client_secret_basic
            authorization-grant-type: authorization_code
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
            scope:
              - openid
              - profile
        provider:
          company:
            issuer-uri: https://login.example.com
~~~

Illustrative example only; production requires:

- Accurate client registration and redirect URI at the OP.
- Secure client secret/key storage, never committing real values.
- Authorization Code + PKCE S256 per profile and Spring version used.
- Session/CSRF, callback state, and nonce/issuer mix-up protection where applicable.
- Trusted OP discovery/JWKS and full ID token validation.
- Role/tenant/provisioning configuration never inferred from username or `sub` prefix.

**Client secret does not replace PKCE** in designs requiring both; nor may a public browser client store a client secret inside a JavaScript bundle.

### 12.2. Controller reading `iss` and `sub` from OidcUser

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.oidc.OidcIdToken;
import org.springframework.security.oauth2.core.oidc.OidcUserInfo;
import org.springframework.security.oauth2.core.oidc.user.OidcUser;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
public class CurrentUserController {
    private final IdentityService identityService;

    public CurrentUserController(IdentityService identityService) {
        this.identityService = identityService;
    }

    @GetMapping("/api/me")
    public UserProfile me(@AuthenticationPrincipal OidcUser principal) {
        if (principal == null) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED);
        }

        // Principal was created by a properly configured OIDC login pipeline.
        OidcIdToken idToken = principal.getIdToken();
        String issuer = idToken.getClaimAsString("iss");
        String subject = idToken.getSubject();

        if (issuer == null || subject == null || subject.isEmpty()) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED);
        }

        // Defense-in-depth: compliant OIDC clients must already match UserInfo sub
        // against ID token sub before using UserInfo.
        OidcUserInfo userInfo = principal.getUserInfo();
        if (userInfo != null
                && !subject.equals(userInfo.getSubject())) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED);
        }

        return identityService.loadProfileByVerifiedExternalIdentity(
            issuer, subject);
    }
}
~~~

`IdentityService` and `UserProfile` are application-defined types. This code **does not verify JWT signature/issuer/audience/nonce itself**: it relies on a properly configured and tested Spring OAuth2/OIDC login pipeline. If an authentication principal is forged from untrusted requests, that assumption fails.

**Never** expose `/login?sub=...` reading `sub` from a query parameter instead of an OIDC principal. Nor manually parse an arbitrary `Authorization: Bearer` header as an OIDC ID token when an API should actually accept OAuth access tokens.

### 12.3. Mapping data must preserve the exact subject string

The service layer can use a value object:

~~~java
import java.util.Objects;

public record ExternalIdentityKey(String issuer, String subject) {
    public ExternalIdentityKey {
        Objects.requireNonNull(issuer);
        Objects.requireNonNull(subject);

        if (issuer.isBlank() || subject.isEmpty()
                || subject.length() > 255) {
            throw new IllegalArgumentException("Invalid identity key");
        }
    }
}
~~~

This is an **illustrative minimal check**, not full OIDC validation. Since OIDC subjects are ASCII-bounded and issuers have URL syntax, production can add format checks at ingress **after** token verification; never rewrite `issuer`/`subject` to look "pretty" before lookup.

The Java record preserves `subject` verbatim. Never convert to `long`, lowercase, or merge with username. In databases, enforce a **case-sensitive unique index**, even if the DB's default collation is case-insensitive.

### 12.4. Security chain configuration

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ShopSecurityConfig {
    @Bean
    SecurityFilterChain security(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
                .requestMatchers("/public", "/health").permitAll()
                .anyRequest().authenticated())
            .oauth2Login(Customizer.withDefaults())
            .oauth2Client(Customizer.withDefaults());
        return http.build();
    }
}
~~~

This is not a complete production config: session, CSRF, cookie, logout, error handling, authority mapping, and version-specific OIDC token validation are still required. If `scope=openid` is omitted or the OP does not support OIDC, a generic OAuth2 principal **does not equal** a verified OIDC ID token.

### 12.5. Resource Server uses access tokens, not ID tokens

Orders API has its own configuration:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://login.example.com
~~~

Configuring the issuer is step one; the API still needs expected audience, token type/profile, expiration, scope/authority mapping, and business permission checks. When the AS issues opaque access tokens, the API needs introspection or a supported verification mechanism.

**Never assume** a `sub` inside an access token is always an End-User with an ID token, especially with client credentials or token exchange.

## 13. OIDC discovery, client metadata, and issuer binding

An OP may publish metadata such as `issuer`, `jwks_uri`, `authorization_endpoint`, `token_endpoint`, and `subject_types_supported` in discovery. Clients can register `subject_type` and `sector_identifier_uri` via OP-supported registration mechanisms.

Abbreviated metadata example:

~~~json
{
  "issuer": "https://login.example.com",
  "authorization_endpoint": "https://login.example.com/oauth2/authorize",
  "token_endpoint": "https://login.example.com/oauth2/token",
  "jwks_uri": "https://login.example.com/.well-known/jwks.json",
  "subject_types_supported": ["public", "pairwise"]
}
~~~

This is an explanatory example, not a full valid discovery document. That an OP supports a subject type **does not mean the client is registered with that type**; confirm exact registration.

### 13.1. Never take trust anchors from unverified tokens

A dangerous design flaw:

~~~java
// WRONG: trusting issuer/URL declared by an unverified token.
String issuer = parseJwtWithoutVerification(idToken).get("iss");
String jwksUri = issuer + "/jwks";
PublicKey key = fetchAnyUrl(jwksUri);
trustSubject(parseJwtWithoutVerification(idToken).get("sub"));
~~~

An attacker can forge a JWT with an attacker-controlled issuer, serve matching keys, and trick the client into trusting a forged token. In OIDC, **issuer/client registration must be pre-selected and trusted or bound to the authorization request**, and tokens are verified only using that issuer's authorized metadata/keys.

Avoid dynamic JWKS lookups from a `jku`/`x5u` URL inside a JWT header lacking explicit policy authorization, as that invites key confusion and SSRF.

### 13.2. Protecting multi-issuer login

Suppose Shop Web supports:

~~~text
OP A = https://login.company-a.example
OP B = https://login.partner-b.example
~~~

The client must store the original request's issuer, client registration, redirect URI, and state/PKCE verifier. On callback, never use a browser-supplied issuer to **pick any token endpoint**. This prevents **Authorization Server Mix-Up**; RFC 9207 adds the `iss` parameter in authorization responses when supported by OP and client.

After verifying the ID token:

~~~text
(OP A, sub=12345) ≠ (OP B, sub=12345)
~~~

If login fails to bind the issuer, even `(iss, sub)` lookups can go wrong at the **trusted issuer selection** step, not only in the database.

### 13.3. Never infer issuer from email domain

If Alice has `email=alice@company-a.example`, the app can use the email domain to **suggest home realm discovery** per policy, yet must never assume the ID token comes from a URL concatenated from the email string. The issuer used to verify tokens must be a trusted value configured/chosen via safe discovery.

**Never create account mappings before verifying issuer and signature.**

## 14. Specific pitfalls in subject identifier implementation

| Mistake | Risk | Remediation |
|---|---|---|
| Using `sub` alone as key across multiple issuers | Merges two users sharing a subject string | Use `(iss, sub)` from verified ID token |
| Using email as primary key | Email change/reassignment causes account takeover | Email is a profile claim, never replaces subject |
| Trusting `email_verified` to auto-link across all OPs | Email verification rigor varies across OPs | Linking requires proof and user consent |
| Parsing `sub` as a number | Drops leading zeros or fails syntax | Keep as opaque string |
| Lowercasing `sub` | Merges two subjects differing only in case | Case-sensitive comparison |
| Trusting JWT just because payload contains `sub` | Forged tokens can be crafted easily | Verify issuer/keys/audience/time/nonce |
| Using ID token as API Bearer | Wrong audience and purpose | Use right-resource access token |
| Skipping UserInfo sub vs ID token sub check | Mixes another user's data | Exact match before consuming claims |
| Assuming pairwise `sub` is identical across all sectors | Wrong merges/lost accounts | Respect sectors and migration policies |
| Unkeyed email hash as pairwise subject | Linkable and predictable | OP uses opaque pairwise mapping/protected KDF |
| Changing redirect host without checking sector | Pairwise sub changes unexpectedly | Stabilize sector or use controlled migration |
| Linking two identities by matching email | Attaches attacker to existing account | Proof-of-control on both or trusted admin channel |
| Skipping unique constraint during JIT provisioning | Race creates duplicate users | DB uniqueness + transaction/retry |
| Using case-insensitive DB collation | Distinct subjects collide | Configure binary/case-sensitive comparison |
| Treating `sub` as sufficient for admin role | Privilege escalation | Separate role/tenant/resource policies |
| Using `sid` as user ID | Rotating session loses account | `sid` is session identifier, `sub` is subject |
| Reassigning subject after user deletion | New user inherits old user's data | Never reassign subjects within OP scope |
| Accepting any issuer with a valid JWKS | Issuer confusion | Trust allowlist and issuer binding |
| Logging public subjects everywhere | Tracking/correlation/privacy leak | Data minimization, retention, and pseudonymous logs |

## 15. OIDC subject identifier test matrix

### 15.1. ID token and issuer

| Test | Expected result |
|---|---|
| Valid ID token, right issuer, audience, and subject | Extract `(iss, sub)` and proceed to mapping |
| ID token missing `sub` | Reject per OIDC validation |
| `sub` non-string or exceeds standard length | Reject |
| Decodable JWT with invalid signature | Reject |
| Valid signature from different issuer | Reject for current client registration |
| Valid issuer yet aud meant for another client | Reject |
| Expired JWT or invalid iat/nonce per profile | Reject |
| Callback bound to different issuer than original request | Reject/mix-up protection |
| `sub=AbC` and `sub=abc` from same issuer | Two distinct subjects |
| `sub="00123"` and `sub="123"` | Two distinct subjects |
| Same `sub` across two distinct issuers | Two distinct external identities |

### 15.2. UserInfo and attribute claims

| Test | Expected result |
|---|---|
| UserInfo sub matches ID token sub | May process other claims per policy |
| UserInfo sub differs from ID token sub | **Do not use UserInfo response** |
| UserInfo missing sub | Reject UserInfo response |
| Email changes while `(iss, sub)` stays same | Update email per policy, do not create new user |
| Matching email across two different OPs | Do not auto-merge local users |
| `email_verified=true` from unfamiliar OP | Do not auto-grant account linking |
| `preferred_username` changes | External identity unchanged |
| ID token lacks email | Can still identify via `(iss, sub)` if policy permits |
| `sub` used as role/tenant hint | Reject privilege inference |

### 15.3. Public, pairwise, and sector

| Test | Expected result |
|---|---|
| Public subject same OP for same End-User at two clients | Consistent subject per profile/OP |
| Pairwise subject same End-User across two sectors | May differ; never assume joinable |
| Two clients sharing sector under pairwise registration | Verify exact subject behavior guaranteed by OP |
| Changing redirect host without stable sector URI | Detect risk of subject change |
| Client with multiple redirect hostnames lacking `sector_identifier_uri` | Registration rejected per OIDC when required |
| Sector file omits full list of redirect URIs | Registration rejected |
| Sector URI points to untrusted internal network | Block SSRF/unsafe fetching |
| Pairwise subject hashed directly from email | Security/privacy review fails |
| Switching public to pairwise in production | Migration plan required, never auto-merge by email |

### 15.4. Account linking, mapping, and APIs

| Test | Expected result |
|---|---|
| Two concurrent logins for same `(iss, sub)` | Only one external identity mapping created |
| External identity linked to local user A, caller tries linking to B | Reject unless via secure admin process |
| Linking new provider without reauthentication when policy requires | Reject |
| User disabled in local DB despite valid OIDC token | Reject session/login per policy |
| User lacks tenant membership | Deny tenant access |
| Valid ID token sent to API with wrong audience | Resource server rejects |
| Access token with read scope reads another user's resource | Reject per resource policy |
| Old subject reassigned by OP to another account | Detect OP contract violation, block account takeover risk |
| Issuer migration lacking trusted mapping | Never transfer ownership via email |

## 16. Reasoning scenarios

### Scenario A — Two issuers with the same `sub`

A user logs in via `https://login.a.example` with `sub=5723`. Later a login arrives from `https://login.b.example`, also with `sub=5723`.

**Question:** Can Shop Web treat both sessions as the same person?

**Answer:** Not from `sub` alone. The keys `(https://login.a.example, 5723)` and `(https://login.b.example, 5723)` differ. Link only after proof and policy authorization; matching emails do not prove ownership.

### Scenario B — Email changes while subject stays the same

Alice updates her email from `alice@old.example` to `alice@new.example`; the OP still returns the same issuer and `sub`.

**Question:** Should the application create a new local user?

**Answer:** Not just because email changed. Mapping by `(iss, sub)` still locates the existing external identity. Update email as an attribute per policy, triggering re-verification/notifications if needed.

### Scenario C — Valid ID token, UserInfo belongs to another user

The ID token contains `sub=alice-007`, yet the UserInfo response contains `sub=bob-002` with Bob's email.

**Question:** May the app trust the UserInfo email because it arrived over HTTPS?

**Answer:** No. OIDC requires UserInfo `sub` to **match exactly** the verified ID token `sub`. On mismatch, discard the UserInfo response and investigate token/userinfo binding rather than updating the profile.

### Scenario D — Uppercase in `sub`

The OP issues `sub=AbC-009` to one user and `sub=abc-009` to another. The DB uses a case-insensitive collation.

**Question:** What is the risk?

**Answer:** The DB may treat both identifiers as the same key, causing wrong mapping/account takeover. Treat subjects as case-sensitive strings and enforce case-sensitive unique constraints.

### Scenario E — Changing redirect host

A pairwise client previously used `https://shop.example.com/callback`, then moved to `https://login.shop-new.example/callback` without a `sector_identifier_uri`.

**Question:** Could users lose links to their accounts?

**Answer:** Yes. The OP may use the redirect hostname as the sector identifier, causing pairwise `sub` to change when the sector changes. Maintain a stable sector or migrate mappings via a trusted channel.

### Scenario F — Two clients in the same sector

Shop Web and Shop Mobile are registered pairwise in the same sector at the OP. The dev team assumes pairwise forces every client to receive a totally different `sub`.

**Question:** Is that assumption true?

**Answer:** No. Pairwise binds to the **Sector Identifier**. Clients in the same sector may share a subject identifier per OP mechanism; the privacy goal is isolation across sectors. Never infer subject type from `client_id` alone.

### Scenario G — Login succeeds yet order is denied

Alice holds an OIDC ID token with valid `iss`, `sub`, `aud` for Shop Web. The app calls Orders API with the ID token and gets 401.

**Question:** Should Orders API be configured to accept ID tokens?

**Answer:** No. ID tokens are for the RP to authenticate users. Orders API requires an **access token** with matching audience, type, and scope, then enforces permissions on the specific order.

### Scenario H — Attacker supplies a self-asserted JWT with `sub`

Frontend sends JSON `{"iss":"https://evil.example","sub":"alice-007"}` and the server uses those values to look up an account.

**Question:** Is this safe?

**Answer:** No. `iss` and `sub` must come from a **verified ID token from a trusted OP** within a valid login context, never from request bodies or unverified self-asserted JWTs.

### Scenario I — Merging accounts via `email_verified`

Account A was registered with the corporate OP; a third-party OP returns `email=alice@example.com` and `email_verified=true`. The app auto-links to A.

**Question:** Can this introduce a vulnerability?

**Answer:** Yes. OPs vary in email verification rigor and email lifecycles; emails can change hands. Account linking requires proof of authority over both the existing account and new external identity, with transactions and auditing.

### Scenario J — Switching SSO providers

An enterprise switches OPs and keeps `sub=employee-039`, while `iss` changes.

**Question:** Should the existing mapping be kept using `sub` alone?

**Answer:** No. This is a new external identity key. Use a trusted migration mapping or reauthentication/linking; matching `sub` never justifies dropping issuer binding.

### Scenario K — Client credentials carrying `sub`

Orders Worker obtains an OAuth access token via client credentials where `sub=orders-worker`. The backend treats it as an End-User and loads user data of the same name.

**Question:** What went wrong?

**Answer:** `sub` in an access token depends on token profile/grant type and is not automatically an OIDC End-User. Distinguish service principals from user principals and apply workload-specific authorization.

### Scenario L — Admin rights encoded in subject

An OP returns `sub=admin_alice_007`. The app sees the `admin_` prefix and grants Alice permission to delete accounts.

**Question:** Is this appropriate?

**Answer:** No. Subjects are opaque identifiers, not roles. Roles/permissions must come from trusted sources and follow authorization policy, never inferred from naming conventions.

### Scenario M — Pairwise using unkeyed email hash

An OP computes `sub=SHA256(email + sector)` and claims clients cannot correlate users.

**Question:** Does this guarantee privacy?

**Answer:** Doubtful. Emails are guessable and span a smaller space than random secrets; clients can test common emails or known data to correlate users. OPs should use opaque pairwise mappings or secret-keyed/salted derivations with verifiable privacy properties.

### Scenario N — Concurrent JIT provisioning

Two authenticated callback requests for the same `(iss, sub)` both see "no user yet" and create different local user IDs.

**Question:** How do we fix this?

**Answer:** Enforce a case-sensitive DB unique constraint, wrap in a transaction, and handle conflicts by re-querying the mapping. Never rely solely on a pre-insert SELECT check.

## 17. Identity mapping incident response procedure

If the system discovers erroneously merged accounts, an anomalous subject, or an unplanned OP issuer/sector change, treat it as an **identity-boundary incident**, not merely an avatar display bug.

### 17.1. Ordered investigation

1. **Scope:** which issuer/client registration/sector, which timeframe, and which local users were affected?
2. **Verify token provenance:** were login flows, signature/issuer/audience/nonce checks, and UserInfo subject checks actually enforced?
3. **Inspect mappings:** check unique constraints, DB collation, link/unlink/JIT provisioning paths, and recent migrations.
4. **Audit permissions:** which active sessions/access tokens exist, and which tenant memberships and resource accesses occurred?
5. **Stop further damage:** pause related auto-linking or provisioning without hastily deleting all mappings.
6. **Remediate via trusted channel:** unlink/re-link based on evidence, keep audit trails, and preserve business record integrity.
7. **Handle tokens/sessions:** revoke or block per design; offline JWTs may remain valid until `exp` without denylists/state checks.
8. **Recover:** verify resource ownership and data integrity, never shifting ownership solely from changing an account mapping.

### 17.2. Why fixing the mapping table alone may be insufficient

If Alice was ever mis-mapped to Bob, issued access tokens and sessions may already have been used to:

- Read Bob's orders.
- Alter payment info or resource permissions.
- Mint new refresh tokens/sessions.
- Execute irreversible actions.

Fixing the mapping prevents new bad logins, **yet does not undo data already read or actions already executed**. Inspect audits and API access scope, executing incident response per policy.

### 17.3. Controlling issuer/sector changes

Before releasing changes:

~~~text
Change request:
    old issuer / new issuer
    old sector / new sector
    affected client registrations
    expected sub stability
    mapping strategy
    rollback plan
    migration audit
    regression tests
~~~

Ensure appropriate privacy/security review and stakeholder approval; never treat `sub` as an arbitrary column editable without affecting identity semantics.

## 18. OIDC Subject Identifier architecture checklist

1. **Trust:** accept OIDC principals/ID tokens only from configured trusted issuers; verify signature, audience, timestamps, and nonce where applicable.
2. **Identity key:** use **`(iss, sub)`** to identify external identities; never `sub` or email alone.
3. **String semantics:** keep subject strings verbatim, case-sensitive, max 255 ASCII chars per OIDC; never parse as numbers or use prefixes as roles.
4. **ID token vs access token:** ID tokens belong to RP; resource servers accept access tokens with right issuer/audience/token type.
5. **UserInfo:** require UserInfo `sub` to match ID token `sub` exactly before consuming any claims.
6. **Subject type:** know whether OP/client uses `public` or `pairwise`; never assume identical cross-client behavior across both.
7. **Sector:** for pairwise, manage redirect hosts, `sector_identifier_uri`, and registered redirect URI lists.
8. **Privacy:** apply pairwise properly to limit correlation, protect OP secrets/mappings, and never infer cross-sector identity against policy.
9. **DB mapping:** case-sensitive unique constraint, race-safe transaction/JIT provisioning.
10. **Account linking:** never auto-link by email, username, or email_verified; require proof of identity control.
11. **Multi-tenant:** subject never replaces tenant membership, roles, or resource/action policies.
12. **Issuer migration:** changing issuer changes the external identity key; require trusted migration mappings.
13. **Sector migration:** prevent unexpected sector changes that shift pairwise subjects; test ahead and keep rollback plans.
14. **Lifecycle:** OP never reassigns subjects to other users; handle deprovisioning/recovery/sessions/tokens per policy.
15. **Logging:** minimize storing persistent identifiers, never log raw tokens/codes/credentials, enforce retention and access controls.
16. **Testing:** cover issuer mix-up, UserInfo mismatch, pairwise/public, case sensitivity, linking, JIT races, and API authorization.

### 30-second recap

~~~text
OIDC identity:
    issuer + subject = external identity key
    (iss, sub)

NOT identity key:
    email
    preferred_username
    name
    sid
    client_id

public:
    consistent sub for the same End-User at an OP in public mode

pairwise:
    sub separated by Sector Identifier

UserInfo:
    sub must equal sub in the verified ID token

Resource API:
    needs access token with right aud/scope + resource permissions
~~~

**Conclusion:** `sub` is OIDC's subject identifier—**opaque, case-sensitive, and never reassigned within the issuer's scope**. Applications identify external identities via **`(iss, sub)` from verified ID tokens**, respect whether the OP issues `public` or `pairwise` subjects, verify `sub` when calling UserInfo, and never substitute email/username for identity. Protecting subjects guards the boundary of **who is logging in**, while deciding **what that person may do** still rests on grants, access tokens, audience, scope, tenant, and per-resource authorization.

## References

- [OpenID Connect Core 1.0 — ID Token](https://openid.net/specs/openid-connect-core-1_0.html#IDToken): `iss`, `sub`, `aud`, timestamps, and ID token validation.
- [OpenID Connect Core 1.0 — Subject Identifier Types](https://openid.net/specs/openid-connect-core-1_0.html#SubjectIDTypes): definitions of `public`, `pairwise`, Sector Identifier, and `sector_identifier_uri`.
- [OpenID Connect Core 1.0 — UserInfo Response](https://openid.net/specs/openid-connect-core-1_0.html#UserInfoResponse): UserInfo `sub` and ID token matching requirement.
- [OpenID Connect Core 1.0 — ID Token Validation](https://openid.net/specs/openid-connect-core-1_0.html#IDTokenValidation): verifying issuer, audience, signature, timestamps, and nonce.
- [OpenID Connect Discovery 1.0](https://openid.net/specs/openid-connect-discovery-1_0.html): issuer metadata, JWKS, and `subject_types_supported`.
- [OpenID Connect Dynamic Client Registration 1.0](https://openid.net/specs/openid-connect-registration-1_0.html): `subject_type`, `redirect_uris`, `sector_identifier_uri`.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access token, refresh token, scope, and Authorization Code flow.
- [RFC 7636 — Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636): PKCE S256 protecting authorization codes.
- [RFC 9207 — Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207): issuer binding preventing mix-up with multiple ASs.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): client/issuer binding, token leakage, and modern protections.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access tokens and subject interpretation in token profiles.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): verifying opaque access tokens.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking tokens and grants.
- [Spring Security Reference — OAuth 2.0 Login](https://docs.spring.io/spring-security/reference/servlet/oauth2/login/index.html): OIDC login and client authentication.
- [Spring Security Reference — OAuth 2.0 Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html): JWT/opaque token validation.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): identity management, authentication, and identity-linking risks.
- [OWASP OAuth2 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): authorization flow, issuer security, and token handling.
