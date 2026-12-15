# User-Facing Scope Display

When an application asks a user **"Allow this application to access your data"**, the authorization server (AS) may typically display a **consent** screen explaining which application is requesting access and the extent of those permissions. In OAuth 2.0, an application might send `scope=orders.read orders.write`; however, these technical strings are **not intelligible or sufficiently clear content for a user to make an informed decision**.

For example, a user is connecting a reporting application to the Orders API. A screen showing only `orders.read` may fail to tell them **which organization's orders** the app will read, **how long** access lasts, or whether it has permission to **modify/delete data**. Conversely, a screen saying "Only view order totals" when the actual token carries `orders.write` is a **misleading description that risks exceeding the disclosed permissions**.

The lesson **"User-Facing Scope Display"** belongs to the **Consent** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. It focuses on translating **technical scopes** into truthful, contextual, auditable consent content; while distinguishing requested/approved/granted permissions, JWT and opaque access tokens, OAuth 2.0/OpenID Connect (OIDC), issuer–audience, tenants, storage, revocation, and the risks of stolen or replayed tokens.

> **Principle:** **Displayed scopes are a user-friendly interpretation of permissions, not a security authority.** The AS must decide grants based on registration/policy and consent; access tokens must reflect the permissions actually granted; resource servers must verify tokens and enforce permissions on every API/resource.

## 1. What Is Scope and How Does It Relate to Consent?

**OAuth 2.0 scope** is a way to represent the range of permissions an application requests to be granted, typically as a space-delimited list of strings. Example:

~~~http
GET /authorize?response_type=code
  &client_id=reports-web
  &redirect_uri=https%3A%2F%2Freports.example.com%2Fcallback
  &scope=orders.read%20orders.write
  &state=<random-state>
  &code_challenge=<pkce-s256-challenge>
  &code_challenge_method=S256 HTTP/1.1
Host: auth.example.com
~~~

This is an **illustrative line-wrapped** request. In real HTTP, the URI query sits on one line and requires URL encoding. `scope` is purely a **client request**. The authorization server retains authority to check registration, user/session, consent, tenant, resource, and policies before issuing tokens.

A system may allow a client to request `orders.read` yet **forbid** requesting `orders.write`; or the user might deny part of it or have already granted access previously. A client cannot manufacture permissions simply by changing the `scope` parameter.

### 1.1. Consent Does Not Equal Authentication

| Concept | Question to Answer | Example |
| --- | --- | --- |
| **Authentication** | Who is the user? | User logs in with passkey/MFA |
| **Client authentication** | Which OAuth client is requesting tokens? | Backend authenticates with private-key JWT |
| **Consent** | Does the user agree to let the client request a set of permissions in this context? | Allow reporting app to **read orders** |
| **Authorization/grant policy** | Is the AS actually permitted to grant those permissions? | Client is only registered for `orders.read` |
| **Resource authorization** | What may this access token do with a specific resource? | Only read orders belonging to tenant Acme |

**A user clicking "Allow" does not mean the client is permitted to do everything.** A user may lack permission to export sensitive data; consent cannot grant beyond the user's own rights or AS policy. With the **client credentials grant**, app-only tokens have no consenting user in the transaction; permissions typically originate from administrators or workload policies.

### 1.2. OAuth 2.0 Does Not Mandate Showing a Consent Screen Every Time

Under RFC 6749, the AS interacts with the resource owner to obtain an authorization decision according to policy. Some AS implementations may rely on **stored grants**, first-party rules, or administrative policies and avoid re-displaying the consent screen on every login. **Whether to display it, who is authorized to grant, and which scopes require explicit agreement** depend on the issuer, profile, client registration, and organizational rules.

What matters: whether or not a consent UI appears, **the AS must have a valid basis for the grant**, and the resource server still must verify the token per policy.

## 2. Distinguishing Requested, Display, Approved, and Granted Scopes

Do not conflate four sets of information:

1. **Requested scopes**: permissions the client asks for at the authorization endpoint.
2. **Display permissions**: descriptions **matching the permission set/conditions** presented by the AS for the user to view.
3. **Approved permissions**: the portion the user confirms when given a choice; may be all, a subset, or denial.
4. **Granted scopes/authorization details**: permissions **the AS actually decides to issue**, after intersecting client registration, policy, user entitlements, and consent.

~~~mermaid
flowchart TD
    A["Client sends requested scopes"] --> B["AS verifies client registration,\nresource/audience, user/tenant policy"]
    B --> C["AS builds safe permission display\nlabels and descriptions from trusted catalog"]
    C --> D{"Does user/administrator approve?"}
    D -->|Deny| E["access_denied / halt grant"]
    D -->|Approve within bounds| F["AS persists consent/grant per policy"]
    F --> G["AS issues authorization code and tokens"]
    G --> H["Client inspects actually granted permissions"]
    H --> I["RS validates access token\nand resource-level permissions"]
~~~

A simple mental model:

~~~text
Requested:      orders.read, orders.write, payments.refund
Registered:     orders.read, orders.write
User decision:  only allow orders.read
AS policy:      user lacks orders.write permission

Granted:        orders.read
Display:        "View orders" (must not describe edit rights)
API:            GET evaluated; POST denied if permission missing
~~~

This is a **hypothetical example**; not every AS permits per-scope selection. Some OPs/ASs approve or deny the **entire request**; an app wanting fewer permissions may need to start another authorization request.

### 2.1. Safe Relationship Between Permission Sets

In a simple scopes model, what is granted must not exceed what the AS allows:

\[
G \subseteq R \cap C \cap P
\]

Where \(G\) is the granted permission set, \(R\) is client-requested permissions, \(C\) is client-registered permissions, and \(P\) is policy-allowed permissions. User consent (when applicable) acts as an **additional** constraint, never a bypass around limits.

This expression illustrates the principle and **does not replace token issuance algorithms** in RFCs or rich authorization semantics. Scopes may have dependencies, defaults, or issuer-specific policies; contracts must be clearly defined rather than doing arbitrary string set math.

### 2.2. Do Not Infer Permissions from On-Screen Text

Wrong:

~~~text
if consentScreen.contains("Allow reading orders"):
    authorize("orders.read")
~~~

Right:

~~~text
trusted AS grant -> granted scopes / permissions
                    -> access token / introspection
                    -> RS checks endpoint + object policy

consent text -> helps user understand permissions, NOT a security authority
~~~

The interface may change languages, lose connection, or render partially. **Security must rely on grants/claims/metadata from verifiable sources**, not parsing UI text.

## 3. Translating Technical Scopes into Intelligible Permissions

An **AS-controlled display catalog** can map scopes to labels, explanations, and sensitivity levels:

| Technical Scope | Suggested Display Label | User-Facing Description | Nature |
| --- | --- | --- | --- |
| `orders.read` | **View orders** | View information on orders you are authorized to access in the selected organization | Read business data |
| `orders.write` | **Create and update orders** | Create or modify orders within the authorized organization scope | Write/modify data |
| `orders.delete` | **Delete orders** | Delete orders if permitted by organizational policy | High-risk action |
| `reports.export` | **Export reports** | Download reports that may contain viewable data | Data exfiltration risk |
| `profile.read` | **View profile** | Read profile information per policy and granted data | User information |
| `payments.refund` | **Process refunds** | Perform refund operations within approved limits and policies | Sensitive financial permission |

The scopes in this table are **examples from a hypothetical system**, not mandatory standard scopes across every OAuth server. A name like `orders.write` might include deletion in one system while excluding it in another. **Labels must accurately reflect the Resource Server semantics in that specific system.**

### 3.1. Never Display Only a Machine Name

For example, an interface showing only raw machine scope names is far harder to understand than clear permission phrasing:

~~~text
CONFUSING:
  App requests scopes:
  orders.write, payments.refund

CLEARER:
  Finance Reporting App wants to:
  - Create or update orders you are authorized to manage.
  - Process refunds within granted permissions and limits.

  Scope: Organization Acme
  Decision: [Deny] [Continue]
~~~

**Be cautious with "Continue"**: the confirmation button should make the consequences unmistakable. For sensitive permissions, "Allow the permissions above" is usually clearer than "Continue".

### 3.2. Descriptions Must Neither Overstate Nor Understate Actual Permissions

| Error Type | Consequence |
| --- | --- |
| `orders.write` displayed as "View orders only" | Data modification rights are hidden from the user |
| `orders.read` displayed as "Manage all orders" | User may mistakenly believe the rights are huge |
| `reports.export` omits external data download | Fails to clarify copying/exfiltration capability |
| `payments.refund` says only "Manage payments" | Fails to specify risky refund operations |
| "Access all organizations" when token works only for Acme | Wrong context, erodes trust |
| "Acme organization only" yet token spans multiple tenants | Severely conceals actual permissions |

**One scope can confer multiple API actions.** When mapping, inspect all relevant endpoints and resource policies; do not mechanically infer meaning from `.read`/`.write` suffixes.

## 4. What Must a Good Consent Screen Answer?

At minimum, users should understand:

- **Which app** is requesting (AS-verified name, publisher/organization where available).
- **Which account** is used, and **which tenant/organization** if multi-tenant.
- **Which actions**: view, create, update, delete, export, send, spend money.
- **Which data**: profile, email, calendar, orders, customers, payments.
- **Scope boundaries**: only data the user can view or all organizational resources.
- **Duration and persistence**: per-session, offline/refresh enabled or not, where to revoke.
- **Who may approve**: current user or administrator; which rights are policy-determined.
- **Consequences of denial**: which features the app may lose, without auto-granting permissions.

Hypothetical consent UI example:

~~~text
APPLICATION WANTS TO CONNECT

Internal Reporting (verified by organization administrator)
Account: user@example.com
Organization: Acme

Application requests:
  ✓ View orders this account is permitted to view
  ✓ Export reports from those orders

Application is NOT permitted to:
  - Create, edit, or delete orders
  - Process payments or refunds

You can manage/revoke connected permissions under
Connected Applications in your account settings.

[Deny]          [Allow 2 permissions]
~~~

**Verified publisher info should appear only when the AS actually operates a verification mechanism.** Do not take a client's name/logo from a query parameter and slap a "verified" badge on it. "NOT permitted to" statements must reflect actual policies/scopes, avoiding false promises if the app has other access paths.

## 5. Who Owns Scope Labels and Descriptions?

Displayed permission descriptions should be managed by the **authorization server or an internal catalog trusted by the AS**, not arbitrary self-declared text from the OAuth client.

~~~mermaid
flowchart LR
    C["OAuth client\nscope=orders.read"] --> AS["Authorization server"]
    REG["Reviewed scope catalog\nID, description, risk, i18n"] --> AS
    POL["Client registration\nresource/tenant policy"] --> AS
    AS --> UI["Escaped consent screen\nclient + permissions + context"]
    UI --> DEC{"User/admin decision"}
    DEC --> G["AS grant and token"]
    G --> RS["RS verifies scope/audience\nand object-level policy"]
~~~

### 5.1. The Catalog Needs Structure

An illustrative record:

~~~json
{
  "scope": "orders.read",
  "resource": "https://api.example.com/orders",
  "display": {
    "vi": {
      "title": "Xem đơn hàng",
      "description": "Xem đơn hàng trong tổ chức mà bạn được cấp quyền"
    },
    "en": {
      "title": "Read orders",
      "description": "Read orders in authorized organizations"
    }
  },
  "risk_level": "standard",
  "data_categories": ["orders"],
  "allowed_operations": ["read"],
  "display_version": 3
}
~~~

This is an **application-designed schema**, not a mandatory OAuth standard JSON format. Fields like `risk_level`, `data_categories`, and `display_version` help content governance and auditing; **they are not default claims automatically embedded into access tokens by the AS**.

### 5.2. Properties to Enforce

1. **No unknown scopes in granted state:** unregistered scopes or those lacking a valid mapping must be **rejected or handled per safe policy**, never silently hidden from the consent UI while still granted.
2. **Labels decoupled from client input:** prevent attackers from passing `display_name=System Administrator` or malicious HTML/JS.
3. **Resource awareness:** `read` in Payments API means something different from `read` in Orders API; mappings must be issuer/resource-aware.
4. **Versioning:** when scope semantics change, update mappings, review stored consents, and re-prompt as needed.
5. **Translation parity:** Vietnamese/English translations must express identical permissions; never hide sensitive rights in one language.
6. **Defense in depth:** HTML escaping, CSP, restricting untrusted Markdown/HTML, and disallowing arbitrary client URLs as hyperlinks.

### 5.3. Why Not Let Clients Choose Consent Text Freely?

A malicious app could request `payments.refund` while supplying the description "View balance". If the AS displays client-supplied text unchecked, users will consent based on **false information**. Clients may propose metadata during registration, but the AS must **review and bind content to actual permissions** before use.

## 6. OAuth Scopes, OIDC Scopes, and User Claims

An OIDC request often includes values like:

~~~text
scope=openid profile email
~~~

In **OpenID Connect Core**, these scopes carry specific meanings. They are not equivalent to custom API scopes like `orders.write`.

| OIDC Scope | Content to Explain | What Must Not Be Promised |
| --- | --- | --- |
| **`openid`** | App requests OIDC to identify the authenticated user | Does not mean the app can read full profiles or every API |
| **`profile`** | May request standard profile claims such as name, username, avatar, locale... | Not every claim is guaranteed to be returned |
| **`email`** | Requests email and `email_verified` status per OIDC policy | Does not guarantee email always exists/is verified |
| **`phone`** | Requests phone number/`phone_number_verified` when present | Does not guarantee the OP holds a phone claim |
| **`address`** | Requests address info per OIDC | Does not guarantee all address fields are available |
| **`offline_access`** | Requests access when the user is not interactive, typically tied to refresh tokens | Does **not** itself guarantee a refresh token will be issued |

Illustrative phrasing:

~~~text
openid:
  "Sign in to the application using this account."

profile:
  "View basic profile information, such as name and avatar,
   if provided by the account."

email:
  "View your email address and email verification status, if available."
~~~

**Never describe `openid` as "full account access".** ID tokens are for OIDC clients to verify authentication outcomes, whereas access tokens are for resource servers; profile data may arrive via ID token or UserInfo depending on profile and scope/consent.

### 6.1. Actual Claims Are Not Always Equal to Nominal Scopes

A client requesting `profile` does not mean it will receive every claim. The OP may return a subset depending on consent, privacy policy, claim availability, or configuration. The UI should use accurate phrasing like **"may view..."** or list the claims actually requested/permitted under the OP's contract.

### 6.2. Do Not Use ID Tokens as API Access Tokens

An OIDC client may receive an ID token with `aud=client_id`. A Resource Server must receive an access token intended for the API and verify `iss`, `aud`, expiration, and scope. **Displaying OIDC scopes in consent does not permit sending an ID token to the Orders API as a bearer access token.**

## 7. Displaying Long-Lived Access: `offline_access`

`offline_access` is especially prone to user misunderstanding. If a client asks for access **when the user is no longer using the app**, the consent screen should clearly explain the **continued access under policy** and how to manage/revoke it.

Example:

~~~text
Application wants to maintain ongoing access

Report Sync App may continue syncing orders while you
are not using the app, as long as the connection remains
active and your account/organization still permits it.

You can revoke access under Connected Applications.

[Deny]          [Allow offline access]
~~~

**Only display this promise when the grant genuinely supports background access and within current duration/policy.** OAuth/OIDC may permit the AS to return a refresh token, yet the `offline_access` scope does not guarantee the AS will issue one. OIDC also imposes consent/response-type rules when handling offline access requests (such as `prompt=consent` conditions in certain contexts).

### 7.1. Refresh Tokens, Rotation, and Replay Risks

If a client receives a refresh token, it can request new access tokens without further user interaction, within AS limits. For public clients, refresh tokens require **sender constraints or rotation/reuse detection** per applicable policies/best practices. Consent UI does not replace:

- Storing refresh tokens in protected storage;
- Refresh token rotation and grant/token-family revocation;
- TTL, session/policy checks, and logout semantics;
- Narrow access token audiences/scopes;
- RS authorization on every API call.

**Refresh token theft is a different risk from a user consenting to a scope.** A copied refresh token can prolong the ability to mint new tokens until detected or revoked, so the screen must be candid about long-lived access.

## 8. Audience/Resource Indicators: Displaying "Where Is Data Read?"

Scope alone often does not uniquely identify which **resource server** receives the token. A client may request:

~~~text
scope=read
resource=https://api.example.com/orders
~~~

`resource` is standardized in **RFC 8707** where supported by the AS. A bare `read` scope is too ambiguous. The AS may use resource indicators, registration, and policy to determine token audience; the RS must verify the corresponding **`aud`**.

Example of distinct labels:

| Resource | Scope | Displayed Permission |
| --- | --- | --- |
| Orders API | `read` | View authorized orders |
| Payments API | `read` | View authorized payment transactions |
| Contacts API | `read` | View authorized contacts |

**Do not map solely on the string `scope=read` if the issuer serves multiple APIs.** The catalog needs namespacing (issuer, resource/audience, scope ID), and consent must reflect the resource where the token will be used.

### 8.1. A Resource Indicator Is a Request, Not a Guaranteed Audience

Sending `resource=https://api.example.com/orders` does not oblige the AS to issue a token for that URL. The AS must verify allowed resources, scopes, and grants. **The actual issued token or introspection metadata** determines what permissions the RS may accept.

### 8.2. Consent Across Multiple Resource Servers

If a client requests read permissions for both Orders and Payments, the screen should **group by service and risk level**, rather than collapsing them into a single line "View data". If the user approves only Orders yet the system does not support partial grants, the AS should reject the request or force the client to initiate a narrower request per policy, never silently granting Payments.

## 9. Scopes in Multi-Tenant and Organizational Applications

In multi-organization systems, **`orders.read` does not state which tenant's data the user wants to share**. A user might belong to both Acme and Globex yet want to connect the reporting app only to Acme.

Illustrative screen:

~~~text
Application: Internal Reporting
Account: user@example.com

Applicable organization: Acme

Proposed permissions:
  ✓ View orders in Acme that your account may read
  ✓ Export reports belonging to Acme

Does not include organization Globex.

[Deny]          [Allow for Acme]
~~~

**Only use phrasing like "Does not include Globex" if the token/grant and RS policy genuinely restrict access to Acme.** If the AS grants permissions across all of the user's organizations, the screen must never promise only one.

### 9.1. Where Is the Tenant Bound?

A contract may use a custom `tenant_id` claim, resource-specific authorization details, or grants stored at the AS. These are **not out-of-the-box standard claims across every OAuth provider**. The RS must enforce actual data permissions:

~~~sql
SELECT *
FROM orders
WHERE id = :order_id
  AND tenant_id = :verified_tenant_id;
~~~

`:verified_tenant_id` must come from **verified grants/claims**, never trusting client-supplied `X-Tenant-Id` headers, form fields, or URLs as proof of authorization.

### 9.2. Admin Consent Differs from User Consent

An organization may mandate that only an **administrator** can grant an app organization-wide read access. Regular users cannot grant `reports.export.all` for all employees.

The UI must distinguish:

- **User-delegated consent:** the app operates within permissions the user already holds, per grant.
- **Admin/organization consent:** an administrator grants organizational permissions under verified policy.
- **App-only/service grant:** unbound to a logged-in user; permissions stem from registration/management policy.

A regular user clicking "Allow" is **not proof the user is authorized to create an organization-wide grant**. The AS must verify roles/admin entitlements from a trusted source.

## 10. Granular Consent and Per-Scope Selection

Some systems allow users to toggle individual permission groups on or off:

~~~text
Reporting App wants to:

[x] View orders
[x] Export reports
[ ] Create/update orders (not required for basic features)

[Deny]          [Allow selected permissions]
~~~

This UX is valid **only if the AS actually supports partial consent**. Scopes may have dependencies; for example, `reports.export` might only be valid when `orders.read` is granted. If a user unchecks a mandatory scope, the AS may deny or issue a subset, and the client must **handle the permissions actually granted**.

### 10.1. Integrity Between UI and Server

Do not trust checkboxes submitted by the browser to grant extra scopes outside the original transaction:

~~~text
original_request = {orders.read, reports.export}
browser_submit   = {orders.read, reports.export, payments.refund}

AS must reject/ignore scopes outside original_request,
client registration, and contract policy.
~~~

Scope/permission lists in an HTML form can be altered via developer tools. The AS must re-verify the **server-bound transaction request**, valid options, user/tenant/grant policy, and CSRF/Origin protections.

### 10.2. Grouping Scopes to Reduce Cognitive Overload Without Hiding Permissions

With dozens of scopes, grouping can help:

~~~text
Data read permissions
  - View orders
  - View related customer details

Data modification permissions
  - Create/update orders

Sensitive data permissions
  - Export customer lists
~~~

Groupings must let users **expand and view details**, especially for high-risk permissions. Never lump `payments.refund` and `orders.read` together under a vague label like "Better experience".

## 11. Incremental Consent: Requesting Permissions Only When Needed

**Incremental authorization/consent** is the practice where an application initially asks for a minimal permission set, then requests more when the user invokes a feature requiring new permissions. Exact behavior depends on the AS/provider/profile; not every authorization server automatically accumulates scopes.

Example:

~~~text
First time user connects:
  requested: openid profile orders.read
  use case:  view orders overview dashboard

Later user clicks "Export report":
  requested: reports.export (and dependent scopes, if needed)
  use case:  generate report file

AS checks existing grant and policy; if needed, requests
additional consent only for the new permissions.
~~~

**Benefits:** users understand the context of the request, face fewer broad upfront demands, and blast radius shrinks if a token leaks. Still, the client must anticipate the user declining the extra permission and provide fallback UX.

### 11.1. Never Assume "New Scope = Permanent Additive Merge"

The AS may:

- Issue a new access token with the **union** of old and new permissions;
- Issue a separate token with only the **new/narrow** permissions;
- Return a reduced-scope token or ask the user to re-select;
- Reject because client/user/policy forbids it.

Clients must inspect the **actual granted `scope`** in the token response or metadata per contract. Never reuse assumptions from stored consent to treat every token as carrying `reports.export`.

### 11.2. Fresh Consent When Scope Semantics Change

If `orders.read` previously only showed order lists, yet a new release expands it to include shipping addresses or payment info, **the old description may no longer be accurate**. AS/resource owner policies may need to:

1. Version the catalog and govern changes;
2. Determine whether old grants require **re-consent** or narrowing;
3. Issue tokens under consistent policy;
4. Update audits and explain the new permissions;
5. Ensure clients cannot use the new capability until the user agrees or the grant is approved.

Never silently alter semantics while keeping an "only view" label if the app now gains export/delete rights.

## 12. Sensitive Scopes and Step-Up Authentication

Permissions like `payments.refund`, `customers.export`, `orders.delete`, or org-admin rights carry higher risk than reading basic info. The consent screen must **truthfully convey the impact**, yet sometimes simply reading and clicking Allow **is not enough security policy**.

### 12.1. Multiple Layers of Control May Be Required

| Layer | Goal |
| --- | --- |
| Clear description on consent UI | Helps user understand permissions and consequences |
| Client registration / app verification | Limits which apps may request sensitive permissions |
| User/administrator entitlements | Never grants beyond actual authority |
| Step-up authentication | Requires higher assurance/recency of auth for high-risk actions |
| Approval workflow | E.g., admin/two-person approval per internal policy |
| Token TTL/sender constraint | Limits impact if an access token is stolen |
| Resource-server authorization | Enforces amounts, tenants, object ownership, and business rules |

### 12.2. OIDC `prompt`, `max_age`, and `acr_values` Are Not Scopes

An OIDC request might ask for:

~~~text
scope=openid payments.refund
prompt=login
max_age=300
acr_values=urn:example:loa:high
~~~

These parameters govern **interaction requirements and authentication level/recency**, not granting `payments.refund`. The client must verify the actual authentication result (`auth_time`, `acr`, `amr` when used by profile/policy), and the AS must evaluate refund permissions independently.

`prompt=consent` in OIDC asks the OP to initiate a consent re-prompt context per profile; **it does not guarantee every requested scope will be approved**. Some systems may require appropriate prompts or approvals for offline access.

### 12.3. Do Not Hide Sensitive Permissions Inside Broad Scopes

If `payments.manage` actually encompasses **refund** and **payout**, the label "Manage payments" may be insufficient. Users must clearly see the actual financial operations or detailed breakdown. If a scope is too broad to explain honestly, consider **designing finer-grained scopes** per action/resource rather than just tweaking copy.

## 13. Rich Authorization Requests: When Simple Scopes Are Not Enough

A scope like `payments.write` cannot describe **amount, recipient, transaction type, or expiration**. **RFC 9396 — Rich Authorization Requests (RAR)** defines how clients express structured `authorization_details`, where supported by the AS.

Example of a **hypothetical** profile request (JSON before URL encoding or back-channel submission):

~~~json
[
  {
    "type": "payment_initiation",
    "actions": ["initiate"],
    "locations": ["https://api.example.com/payments"],
    "instructedAmount": {
      "currency": "VND",
      "amount": "500000"
    },
    "creditorName": "Nha cung cap A"
  }
]
~~~

Illustrative business fields depend on the profile/AS and **are not a mandatory universal schema for every RAR implementation**. When consent is transaction-based, the screen can display:

~~~text
Payments App proposes:

Create a transfer order for 500,000 VND
Recipient: Supplier A
Funding source/account: selected and authorized account

Applies only to the confirmed transaction.

[Deny]          [Confirm request]
~~~

**Do not let a client write "500,000 VND" into consent text while the AS actually grants permission to transfer arbitrary amounts.** The AS must display **canonicalized/validated values bound to the granted authorization details**. The resource server must verify transaction binding and limits before execution.

### 13.1. Scope and `authorization_details` Can Coexist

`scope` describes general permissions (e.g., view payments), whereas `authorization_details` describes permissions for a specific operation. The AS must decide permitted combinations to avoid granting broader access than the user approved.

### 13.2. Protecting RAR Data from URLs/Logs

Sensitive permission JSON or personal data may grow too long and be unsuitable for browser query strings. **Pushed Authorization Requests (PAR, RFC 9126)** and **JWT-Secured Authorization Requests (JAR, RFC 9101)** can reduce request exposure/tampering where supported. However, PAR/JAR **do not automatically guarantee accurate consent text**; the AS still must validate data, render safely, and apply grant policy.

## 14. Consent Must Be Bound to the Right Client, User, Tenant, and Resource

A consent record **must never be just** `userId=42, consented=true`. Without context, consenting to view a profile could inadvertently grant write rights in another organization.

A logical record might include:

~~~text
ConsentGrant:
  grant_id
  issuer_id
  resource_owner_id
  oauth_client_id
  resource_audience
  tenant_id                  (when policy has tenant binding)
  scopes_granted
  authorization_details      (when applicable)
  permission_catalog_version
  consent_ux_version
  approved_at
  expires_at / policy_version
  revoked_at
  approval_actor_type        (user/admin/policy per contract)
~~~

This is an **illustrative data model**, not RFC-mandated fields. An AS may hold grants from admins, sessions, policies, or interactive users; grant types must be distinguished to avoid confusing user consent with organizational privileges.

### 14.1. Never "Reuse Consent" Out of Context

| Scenario | Should Old Consent Be Automatically Treated as Sufficient? |
| --- | --- |
| Same client, user, resource, scopes, tenant, policy still valid | Possibly, if AS permits |
| Same client adding `orders.write` | **No** automatic grant of new rights; inspect/re-consent |
| Same app switching from Acme to Globex | **No** automatic cross-tenant expansion unless grant permits |
| Same scope name switching to Payments API | **No** if audience/resource differs |
| Client changes publisher/ownership under strict policy | Re-evaluate trust/consent |
| Scope is redefined to be more sensitive | Version/policy update and likely re-consent |
| User removed from organization | Grant/tokens must be restricted/revoked per policy |

### 14.2. Consent Logs Differ from Token Storage

A consent record can store **permission metadata** and decision timestamps. It **should not store raw access tokens, refresh tokens, or authorization codes merely for auditing**. For traceability, record controlled grant IDs/token IDs, key aliases, client/tenant references, and event outcomes, enforcing policy-based retention.

### 14.3. Concurrency When Two Consent Windows Are Open

Two browser tabs can open two authorization transactions with different states, scopes, and tenants. The AS must bind the form submission to the **exact transaction**, enforce CSRF protection, verify the transaction is still valid, and **never use a single global consent variable** for the latest request.

If the user revokes consent in tab A while tab B submits approval based on stale data, the AS needs appropriate version/consistency policy; never resurrect revoked permissions just because an old form was submitted late.

## 15. Protecting the Consent Screen Against Spoofing and Abuse

The consent UI typically resides on the **trusted authorization server**, yet attackers can still lure users to a genuine authorization request belonging to a malicious client.

### 15.1. Consent Phishing

An attacker registers an app with a name resembling an internal app and sends a link:

~~~text
https://auth.example.com/authorize?
  client_id=unverified-lookalike-app
  &scope=profile%20email%20reports.export
  &response_type=code
  &...
~~~

The user sees the **real login domain**, yet the approved client may be the attacker's registered application. OAuth does not guarantee that every registered client is trustworthy.

Measures:

- Display client name, **verified publisher where available**, trust status, and requested permissions.
- Never accept brand/logo or consent content from arbitrary URLs.
- App verification/review and restrict sensitive scopes by registration.
- Warn "Approve only if you intentionally initiated connecting this application".
- Never force users to approve unnecessary permissions to finish basic actions.
- Monitor abuse rates, client provenance, and authorization anomalies.

**A genuine AS page does not guarantee the permission request is safe.** Consent is a user decision on a **specific transaction**, requiring full disclosure.

### 15.2. Open Redirect and Publisher Spoofing

The AS must validate `redirect_uri` against registration, never forwarding authorization codes to arbitrary URIs; clients must not let redirect callbacks act as open redirects. External permission descriptions, client names, or logos must be vetted/sanitized to prevent XSS and clickjacking.

### 15.3. Defending Against CSRF and Clickjacking on Consent Screens

An **Approve/Deny** POST must be bound to:

1. Authenticated user session with matching identity;
2. Corresponding authorization transaction/state;
3. CSRF token or appropriate anti-CSRF mechanism;
4. Origin/Referer policies and SameSite cookies as appropriate;
5. Server-validated client/resource/scopes/tenant;
6. Unexpired/unused/un-cancelled transaction.

**Never auto-approve via GET requests** or rely solely on a query parameter like `approved=true`. Apply appropriate anti-clickjacking measures (such as CSP `frame-ancestors`), session fixation protection, and HTTPS.

### 15.4. PKCE Is Not a Consent Mechanism

**PKCE (RFC 7636)** binds an authorization code to a verifier to mitigate code interception. It **does not prove the user saw and agreed to the displayed permissions**; it does not replace CSRF defense, app verification, redirect validation, or the permission catalog.

## 16. Language, Accessibility, and Permission Transparency

A technically accurate consent screen that is hard to read, inconsistently mixes languages, or hides the deny button can still drive wrong decisions.

### 16.1. Labeling Principles

| Do | Avoid |
| --- | --- |
| "View orders you are permitted to access" | "read_0x56 / SCOPE_ORDERS_READ" |
| "Add or update orders" | "Improve app experience" |
| "Export customer data" | "Manage contacts" if it includes bulk export |
| "Maintain access while you are not using the app" | "Stay connected" without mentioning offline access |
| "Applies to organization Acme" | "On your account" when multiple tenants exist |
| "You can revoke under Connected Applications" | "You have full control" with no actual revocation path |

### 16.2. Accessibility and Small Screens

- Labels and descriptions must follow a clear screen-reader reading order;
- Checkboxes/buttons must have labels, focus states, and keyboard navigation;
- Never rely on color alone to distinguish read/write permissions or risk levels;
- Do not bury sensitive permissions behind an obscure "See more" toggle;
- Display tenant scope, client identity, and consent actions clearly on small viewports;
- Allow grouping permissions for review, yet **never hide** critical privacy/financial rights.

### 16.3. Avoiding Decision Manipulation Techniques

Never make the **Allow** button disproportionately prominent while making **Deny** barely visible, do not use baseless fear-inducing messaging, and do not pre-check sensitive scopes as approved if policy requires explicit selection.

**Content must match granted permissions**, even when users switch languages or UI A/B tests run. Periodically reconcile translations and the scope catalog via expert review.

## 17. Java 17: Building Display Permissions from a Trusted Catalog

The following example illustrates a **server-side permission catalog**. The authorization server validates requested scopes and client registration before returning a permission view list from the vetted catalog. **This is illustrative Java domain code, not a built-in API in Spring Authorization Server.**

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class ConsentPermissionCatalog {
    public record PermissionDefinition(
        String scope,
        String titleVi,
        String descriptionVi,
        String risk
    ) {}

    public record PermissionView(
        String scope,
        String title,
        String description,
        String risk
    ) {}

    private static final Map<String, PermissionDefinition> CATALOG =
        Map.of(
            "orders.read",
            new PermissionDefinition(
                "orders.read",
                "Xem đơn hàng",
                "Xem đơn hàng trong tổ chức được cấp quyền",
                "standard"
            ),
            "orders.write",
            new PermissionDefinition(
                "orders.write",
                "Tạo hoặc cập nhật đơn hàng",
                "Thay đổi đơn hàng khi có quyền tương ứng",
                "sensitive"
            ),
            "reports.export",
            new PermissionDefinition(
                "reports.export",
                "Xuất báo cáo",
                "Tải xuống báo cáo trong phạm vi được cấp",
                "sensitive"
            )
        );

    private ConsentPermissionCatalog() {}

    public static List<PermissionView> forConsent(
        Set<String> requested,
        Set<String> clientRegistered,
        Set<String> permittedByPolicy
    ) {
        if (requested == null
            || clientRegistered == null
            || permittedByPolicy == null
            || requested.isEmpty()) {
            throw new IllegalArgumentException("Invalid scope request");
        }

        // Intentionally fail closed instead of silently hiding unknown scopes.
        if (!CATALOG.keySet().containsAll(requested)
            || !clientRegistered.containsAll(requested)
            || !permittedByPolicy.containsAll(requested)) {
            throw new IllegalArgumentException(
                "Requested scopes are not displayable or permitted"
            );
        }

        List<PermissionView> views = new ArrayList<>();
        requested.stream().sorted().forEach(scope -> {
            PermissionDefinition def = CATALOG.get(scope);
            views.add(new PermissionView(
                def.scope(),
                def.titleVi(),
                def.descriptionVi(),
                def.risk()
            ));
        });
        return List.copyOf(views);
    }
}
~~~

**Significance:**

1. Never accept titles/descriptions from the client's authorization query.
2. Unknown, unregistered, or policy-violating scopes **must not be silently hidden while still issuing tokens**.
3. In this example, the server **rejects the whole request** if any scope is disallowed; an AS supporting **partial grants** may use a different algorithm but must keep UI/decision/token synchronized.
4. Producing a display list **does not mean permissions are granted**. Afterwards, the AS still authenticates the user, asks consent/checks existing grants, records decisions, and persists grants.
5. In production systems, map by **issuer, resource, client/tenant policy, and locale**, handling dependent scopes, risk levels, and versioning.
6. HTML rendering still must escape data and use safe templates; never use `innerHTML` to insert untrusted text.

### 17.1. Do Not Confuse Display Scopes with Spring Authorities

At the RS, a scope like `orders.read` is typically mapped by Spring Security to `SCOPE_orders.read` when an appropriate provider/profile is configured. However, **`PermissionView.title()` is not an authority**; changing a display label must never alter the permissions checked by the API.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class OrdersResourceSecurity {
    @Bean
    SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()))
            .build();
    }
}
~~~

**Snippet is insufficient for production**: you must configure `JwtDecoder` for the trusted issuer, an **audience validator**, JWS algorithm/key policy, token type, principal type, tenant/ownership, revocation, and CORS/CSRF per architecture. Opaque tokens can use introspection instead of a JWT decoder. Default scope mapping may require customization depending on the AS.

## 18. Secure Server-Side Consent Decision Flow

A general flow, regardless of whether the UI uses Spring MVC, frontend templates, or another framework:

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as OAuth Client
    participant AS as Authorization Server
    participant DB as Grant/Consent Store
    participant RS as Resource Server
    C->>AS: /authorize with scopes, client_id, state, PKCE
    AS->>AS: Validate registration, redirect, issuer, scopes/resource
    AS->>U: Login if needed; render vetted permission catalog
    U->>AS: Approve subset/All or Deny via CSRF-protected POST
    AS->>AS: Revalidate transaction, user, policy, scopes
    AS->>DB: Persist contextual consent/grant metadata
    AS-->>C: Authorization code + state
    C->>AS: POST /token with code + PKCE verifier
    AS-->>C: Tokens with actually granted permissions
    C->>RS: Bearer access token
    RS->>RS: Validate token, scope, tenant, and resource
~~~

**Transactions may skip the consent screen** if the AS holds a valid stored grant/policy. Even then, the AS still must determine granted permissions from trusted sources rather than merely trusting the client request.

### 18.1. AS Pseudocode

~~~text
handleConsentDecision(transactionId, userSession, submittedSelection):
    require authenticated(userSession)
    require csrf_and_origin_valid()

    tx = trustedStore.load(transactionId)
    require tx.active && !tx.expired && !tx.consumed
    require tx.user_context_matches(userSession)
    require registeredClient(tx.client_id)
    require redirect_uri_and_issuer_binding_valid(tx)

    requested = tx.original_requested_scopes
    registered = policy.registeredScopes(tx.client_id)
    permitted = policy.allowedScopes(userSession, tx.resource, tx.tenant)

    require submittedSelection subset_of requested
    require submittedSelection subset_of registered
    require submittedSelection subset_of permitted
    require dependencies_and_risk_policy_hold()
    require correct_admin_authority_if_needed()

    if user_denied:
        mark_transaction_denied()
        return OAuth_access_denied

    atomically_mark_transaction_approved_and_save_grant(
        subject, client, resource, tenant,
        submittedSelection, policyVersion, catalogVersion
    )

    issue_authorization_code_bound_to_transaction()
~~~

**Do not trust `submittedSelection` simply because the server rendered the form.** Browsers can alter checkboxes, client IDs, tenants, transaction IDs, and CSRF fields if unprotected. The AS must load the **original request** from the server-controlled transaction and re-verify every constraint.

### 18.2. Never Conclude Authorization by Writing a Single Boolean

Wrong:

~~~text
userId=42, approved=true
~~~

Safer: store **client, audience/resource, scopes, tenant, specific permissions, actor, version, expiry, and revocation state**. Without knowing what permissions the user agreed to, it is very hard to prove the system did not issue beyond prior consent.

## 19. Clients Must Handle Actually Granted Scopes, Not Requested Scopes

After user approval and code exchange, the AS may return a token response:

~~~json
{
  "access_token": "<opaque-or-jwt-access-token>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read"
}
~~~

Suppose the client originally requested `orders.read orders.write`. In this example, only `orders.read` was granted because the user/policy denied `orders.write` or the AS downscoped per contract.

### 19.1. What the Client Should Do

1. Verify the token response is valid, `token_type` is supported, and expiration and expected issuer/AS match.
2. Determine the **actually granted scope set** from the token response and RFC 6749/provider contract. If `scope` is absent in the response, interpret it per protocol and issuer rules, **never assuming full scopes when the AS constrained permissions in ways not represented**.
3. Enable only features matching the granted permissions and actual resource conditions.
4. If a required scope is missing, guide the user to request more permissions/re-authenticate via an AS-supported flow, rather than auto-retrying broad scope requests indefinitely.
5. Never store raw tokens in analytics, URLs, or persistent localStorage if your threat model forbids it.
6. Never claim "Successfully connected with full permissions" if the grant is only a subset.

### 19.2. RFC 6749 and the `scope` Field in Token Responses

In OAuth 2.0, the `scope` field in the token response is **required when the granted scope differs from what the client requested**, per relevant profile rules. When absent in a valid token response, the client may apply grant/issuer rules; however, in multi-resource, multi-claim, or extended-AS systems, agree on explicit contracts rather than guessing permissions.

**Practical lesson:** the consent UI may state "Allow viewing orders", yet the final token remains what the **resource server must verify** before executing API calls.

### 19.3. The Client Does Not Decide Final Scopes

Wrong:

~~~javascript
// WRONG: looks only at old request and ignores AS outcome.
const canDeleteOrders = requestedScopes.includes("orders.delete");
~~~

Better for feature display:

~~~javascript
// grantedScopes comes from verified token response and AS contract,
// not self-declared URLs.
const canShowDeleteOption = grantedScopes.has("orders.delete");
~~~

**Showing/hiding buttons on the client is merely UX.** The API still must enforce `orders.delete`, tenant, ownership, and business policy. Never treat a client-side feature flag as authorization.

## 20. Token Validation: JWT, Opaque, and Consent Boundaries

Consent **is not a token you can send to an API**. After the AS issues an access token, the RS verifies it per profile:

| Check | JWT Access Token | Opaque Access Token |
| --- | --- | --- |
| Issuer/trust | Signature, JWS algorithm/key, `iss` | AS introspection/lookup per trust contract |
| Audience | Validate `aud` | Check resource/audience metadata or binding |
| Expiration | `exp`, `nbf`, clock skew policy | `active`, `exp`, and AS state per contract |
| Granted scope | Actual claims/authorities | Introspection `scope` metadata |
| Principal | User/app-only, client ID/subject per profile | Principal/grant metadata |
| Resource permissions | Tenant, role, ownership, business rules | Tenant, role, ownership, business rules |
| Revocation | Denylist/version/lookup or short TTL | Introspection/cache/invalidation per AS policy |

### 20.1. Consent for `orders.read` Cannot Override Tenant Policy

An Acme user approves `orders.read` for Reports App; the token contains that scope. The client calls:

~~~http
GET /api/tenants/globex/orders/42 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token-for-acme>
~~~

The Orders API must deny if the token/grant is only for tenant Acme or the user lacks permission for order 42. **Consenting to a scope grants neither record ownership nor cross-tenant access.**

### 20.2. Already-Issued Tokens May Remain Valid After Consent Revocation

This must be explained honestly in the "Revoke connected access" UX:

~~~text
10:00  User approves orders.read -> AS issues JWT exp=10:15
10:05  User revokes consent/grant
10:06  RS validates JWT offline only, without revocation lookup
10:15  JWT expires
~~~

If the RS checks only signature and `exp`, previously issued tokens may stay valid **until expiration** even though the grant can no longer mint new tokens. Some systems use denylists, token state checks, short TTLs, or introspection to invalidate early; with opaque tokens, caching `active=true` can also create a delay.

**Do not promise "revoking permissions takes effect immediately across all APIs" unless the architecture genuinely guarantees it.** User-facing text, SLAs, and incident handling must align with revocation design, token caches, and TTLs.

### 20.3. Sender-Constrained Tokens Do Not Replace Consent

**DPoP (RFC 9449)** or **mTLS-bound tokens (RFC 8705)** can mitigate replay if an access token is copied. However, valid sender proof **does not prove the user consented to scopes**; the RS still enforces permissions, issuer/audience, tenant, and policy.

## 21. Managing and Revoking Consent

Users should have an easy-to-find place to view and manage connected apps, if the product supports delegated grants:

~~~text
CONNECTED APPLICATIONS

Internal Reporting
  Organization: Acme
  Granted permissions:
    - View orders
    - Export reports
  Granted: 2026-11-15
  Status: Active

  [View details]  [Revoke connection]
~~~

This information must come from the **trusted consent/grant store**, not a self-declared client scope list. Scopes may be bounded by tenant, account, and individual resource. With multiple grants, the UI must avoid accidentally revoking the whole client when the user only wants to disconnect one organization.

### 21.1. Consent Revocation, Token Revocation, and Logout Differ

| Action | Meaning | Caveat |
| --- | --- | --- |
| **Deny consent** | Do not issue a grant for the current authorization request | Does not automatically erase old grants unless policy states otherwise |
| **Revoke consent/grant** | Withdraws permission for the client to keep acting under the grant | AS must update corresponding token/refresh states |
| **Token revocation (RFC 7009)** | Asks AS to invalidate tokens/grants per policy | RS caches/offline JWTs may retain a lag window |
| **Log user out of AS/OP** | Ends a user authentication session | Does not by default revoke all issued OAuth access/refresh tokens |
| **Uninstall app on device** | Removes local code/app on device | Does not automatically revoke tokens held on the app's backend server |

Therefore, when a user clicks **"Revoke connection"**, the system must specify: revoke refresh token family? invalidate grant? reject new refreshes? are issued access tokens denylisted/introspected? Immediate revocation procedures may be needed for sensitive permissions alongside accurate disclosures.

### 21.2. Changes That Should Trigger Consent Re-Evaluation

- Client requests a **new scope** or more sensitive operations;
- Old scope acquires **new semantics** or additional data;
- User switches to a **different tenant/resource**;
- Publisher/app ownership changes per policy;
- User or admin partially revokes a grant;
- User loses membership/role, client is disabled, or compliance policy changes;
- Refresh token family exhibits reuse/compromise signals.

Not every change requires user re-interaction; some policies must **automatically reduce or revoke permissions** immediately without letting the user override policy.

## 22. OAuth Errors and User-Facing Messages

The consent UI must handle both **Deny** and configuration errors without misleadingly turning technical faults into "user didn't grant enough permissions".

| Error/Status | Source | Correct Action |
| --- | --- | --- |
| `access_denied` | User/AS denied authorization | Terminate transaction, report permission not granted |
| `invalid_scope` | Invalid/disallowed scope | Fix client registration/request, never display fake scope labels |
| `unauthorized_client` | Client not permitted to use flow/permissions | AS denies, do not push user to "approve harder" |
| `invalid_request` | Malformed authorization request | Issue no code/token, diagnose parameters |
| `login_required` | OIDC cannot authenticate silently | Route user through appropriate interaction when permitted |
| `consent_required` | OIDC lacks consent under `prompt=none` | Initiate valid consent interaction if policy allows |
| `invalid_grant` | Bad token exchange code/reuse/PKCE | Initiate proper flow, never auto-fabricate scope/consent |
| `401 invalid_token` from RS | Missing/wrong/expired token | Handle token lifecycle, never modify consent UI to skip validation |
| `403 insufficient_scope` from RS | Valid token lacking endpoint scope | May propose incremental consent per AS policy |
| `403`/object denial | Business authorization | Deny access, never auto-request admin scope to bypass |

Example:

~~~http
HTTP/1.1 302 Found
Location: https://reports.example.com/callback?error=access_denied&state=<matching-state>
~~~

The client must validate `state` on the authorization response **even when the user denies**; never render untrusted `error_description` directly as HTML and never leak authorization codes/tokens into logs.

### 22.1. Never Coerce the User into Approving

If the user denies `reports.export`, the app can continue in **online view mode** if it holds `orders.read`, or explain why export is disabled. **Never retry infinitely or use another scope to circumvent a denial decision.**

## 23. Practical Scenarios

**Scenario A — Displayed "View only" yet AS grants `orders.write`.**

Wrong consent screen or broken grant mapping. Audit the catalog, client registration, consent logic, and token issuance; do not just edit UI copy. You may need to revoke tokens/grants issued beyond what was disclosed.

**Scenario B — Client requests `profile email`, user assumes full account read.**

Unclear description or OIDC scope confusion. Display accurately which claim groups may be shared, distinguish `openid` (authentication) from API permissions, and avoid promising all data is definitely present.

**Scenario C — Acme user approves, Reports App reads Globex.**

Consent record/AS token lacks tenant binding or RS skipped tenant authorization. Constrain permissions by grant and record ownership; clearly display the organization.

**Scenario D — App requests offline access yet UI only says "Sign in".**

User is unaware the app can keep accessing data when the app is closed. Add background-access disclosures and revocation paths; AS/OP still decides whether to issue a refresh token.

**Scenario E — User denies report export permission.**

App must not treat requested scopes as granted scopes. Enable read-only features where policy allows and request export again in context only when triggered by the user.

**Scenario F — Masquerading client named like an internal app.**

A genuine AS domain does not solve consent phishing. The AS must verify apps/publishers before showing "trusted", restrict sensitive scopes, and clearly disclose resource/risks.

**Scenario G — A scope changes meaning after an API release.**

Previously `customers.read` only showed names; now it includes sensitive identity details. Review the catalog, version grants, and require re-consent or revoke/reduce permissions if policy mandates.

**Scenario H — Consent revoked yet JWT remains usable for several minutes.**

RS validates JWTs offline so it misses the revoked grant until `exp`, or introspection cache is stale. Define clear SLAs, TTLs, revocation/denylist/invalidation, and disclose accurately.

**Scenario I — Multiple APIs' `read` scopes collapsed into one line.**

Consent UI only says "View data", omitting Orders/Payments. Distinguish `resource`/`audience`, service names, and data categories so users do not approve blindly.

**Scenario J — Clicking Allow while user is unauthenticated.**

An approval form POST is processed under a stale/wrong user session cookie. The AS must enforce authentication, CSRF, transaction binding, exact user, and scope/policy before creating a grant.

## 24. Security and Consent Truthfulness Test Matrix

| Test Case | Expectation |
| --- | --- |
| Client requests registered `orders.read` | AS displays exact vetted label/description |
| Client requests `orders.write` yet UI says "View only" | Mapping check fails; never issue grant with false description |
| Client requests nonexistent scope | Reject/handle per policy, never grant hidden scope |
| Client requests scope outside registration | Never issue permissions exceeding registration |
| Valid scope yet user lacks entitlement | AS never issues beyond user policy |
| User unchecks optional scope when AS supports partial grant | Token contains only granted scopes |
| Client injects new scope in consent POST form | AS rejects scopes outside original transaction |
| User denies completely | No grant issued; `access_denied` callback with matching state |
| Consent form submitted without CSRF proof | AS rejects approval |
| Consent form replayed after transaction consumed | Never re-issues grants/tokens violating policy |
| Consent form from another tab/issuer | Never mixes transactions or issuers |
| Client self-reported HTML in permission description | AS escapes/sanitizes, no XSS |
| Client picks a name resembling a verified app | Never gets verified status automatically |
| Browser/language switches to English | Permission semantics remain unchanged |
| Screen reader/keyboard-only | Permission names and allow/deny buttons are usable |
| `openid` scope | Not described as API admin access |
| `profile`/`email` scope | Never promises claims the OP might not supply |
| `offline_access` scope | Displays background access impact for corresponding grant |
| OP issues no refresh token despite offline request | Client/UI never assumes token is always present |
| Orders vs Payments audiences both have `read` | Displays resources clearly, never merges wrongly |
| User approves Acme yet requests Globex | AS/RS prevents cross-tenant permission expansion |
| Non-admin user requests org-wide grant | AS refuses to issue org-wide grant |
| RAR payment amount tampered in browser | AS rejects or enforces original transaction value |
| Stored consent when scope grows or shifts meaning | Re-consent/downscope/revocation policy verified |
| Two concurrent consent requests | Grants bind accurately to client/user/resource and state |
| User revokes grant then client requests refresh token | AS obeys revocation policy, never silently re-grants |
| JWT still unexpired after revocation | Test revocation window per SLA/denylist/TTL |
| Stale opaque token introspection cache | Cache expiry never exceeds revocation policy |
| Access token lacks `orders.write`, API POST orders | RS rejects insufficient scope, distrusts consent text |
| Token has right scope yet record belongs to another tenant | RS rejects object-level access |
| DPoP/mTLS-bound token missing sender proof | RS rejects |
| Raw scopes/PII/tokens/codes appear in logs | Security/privacy review fails |
| UI shows only Allow button, hides Deny | UX/security review fails per product requirements |

### 24.1. End-to-End Integration Testing Along AS → Client → RS

1. Send authorization request with scopes, `client_id`, `redirect_uri`, `state`, and PKCE.
2. Confirm the **catalog UI** displays accurate permissions by resource/tenant/client.
3. Submit Approve/Deny/partial per AS capability; attempt form tampering via test client.
4. Exchange authorization code for tokens and inspect **granted scopes**.
5. Call RS with JWT or opaque tokens having matching/mismatched audiences and scopes.
6. Revoke grant and attempt refresh/token reuse per policy and TTL.
7. Inspect logs/traces to confirm zero leakage of codes, access tokens, refresh tokens, or sensitive data.

**Unit tests mocking `Authentication` prove neither accurate consent UI nor that the AS withholds over-privileged scopes.** You must test the full authorization and resource validation path.

### 24.2. Testing Catalog Versioning

When scope definitions change, automatically compare permission mappings against API route policies and grant versions. For instance, adding `orders.delete` capability to `orders.write` at the service without updating the description is a change **that must undergo review**, never treated as a minor doc edit.

## 25. Production Checklist for Scope Display

1. **Trusted scope catalog:** never use free-form text from authorization requests as permission descriptions.
2. **Accurate client identity:** name/app verification/publisher vetted by the AS, never self-proclaimed verified.
3. **Accurate resource/audience:** scopes carry meaning within the API receiving the token.
4. **Accurate tenant and principal:** user/admin/app-only policies are clear, never auto-expanding across organizations.
5. **Truthful permission content:** read, write, delete, export, payment, and offline access must be honestly conveyed.
6. **Never obscure sensitive rights:** clearly state risky actions without lumping them under vague labels.
7. **Accurate OIDC scope semantics:** `openid`, `profile`, `email`, `phone`, `address`, and `offline_access` differ from API scopes.
8. **Granted never exceeds requested/registered/policy:** partial consent where supported must stay consistent with tokens.
9. **Protected approval POST:** authenticated session, CSRF/Origin, transaction/state/issuer, and single-use handling.
10. **Store contextual grants:** client, user/admin actor, resource, tenant, scopes, authorization details, version, expiry/revocation.
11. **Incremental consent where beneficial:** request permissions at point of need, avoiding overly broad upfront asks.
12. **RAR/PAR/JAR per contract:** transaction rights require canonicalization/binding; distrust client self-assertions.
13. **Accessible and multilingual:** screen readers, mobile, keyboard, and translations sharing identical semantics.
14. **Never coerce approval:** clear deny button, proper `access_denied` handling, and graceful feature degradation.
15. **Clients read actually granted permissions:** from token response/introspection/profile, not just requested scopes.
16. **Independent RS enforcement:** signature/issuer/audience/time or introspection, scope, tenant, ownership.
17. **Transparent revocation:** distinguish consent revocation, token revocation, and logout; define TTLs/caches/SLAs.
18. **Protect credentials and privacy:** never log raw codes/tokens/PII/consent form secrets; secure audit logs.
19. **Test failure modes and concurrency:** form tampering, multi-tab, unknown scopes, cross-tenant, stale cache, malicious clients.
20. **Re-evaluate when scopes change meaning:** catalog versioning, policy updates, and re-consent/revocation as needed.

## 26. References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): `scope`, authorization requests, user authorization decisions, token responses, and client/resource roles.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): protecting OAuth grants, redirects, clients, and tokens.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): `openid`, standard scopes, claims, `prompt`, `offline_access`, ID tokens, and UserInfo.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): distinguishing resource/audience from scope.
- [RFC 9396 — OAuth 2.0 Rich Authorization Requests](https://www.rfc-editor.org/rfc/rfc9396): `authorization_details` and structured permissions.
- [RFC 9126 — OAuth 2.0 Pushed Authorization Requests](https://www.rfc-editor.org/rfc/rfc9126): protecting requests via PAR.
- [RFC 9101 — JWT-Secured Authorization Request](https://www.rfc-editor.org/rfc/rfc9101): Request Objects/JAR.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): code interception protection, not a replacement for consent.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): `scope`, issuer/audience, and access token validation.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): status and metadata for opaque/JWT access tokens.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token/grant revocation and limits.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): `invalid_token`, `insufficient_scope`, and Bearer token security.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained access tokens.
- [RFC 8705 — OAuth 2.0 Mutual-TLS](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound access tokens.
- [OWASP API Security Top 10 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): why scope does not replace record-level permissions.
- [Spring Security — OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): scope/authority mapping and validation in Java APIs.

**Takeaway:** **User-facing scope displays must be truthful, intelligible, and contextual interpretations of the permissions the AS is evaluating to grant.** They must clearly identify **which application**, **which data/operations**, **which resource/tenant**, and **whether long-lived access applies**. A client requesting a scope does not mean the AS grants it; user approval cannot exceed registration/policy; consent labels are not an authorization source. After issuance, **JWT/opaque access tokens and the resource server decide actual permissions** based on issuer, audience, expiration, scope, tenant, ownership, revocation, and appropriate token replay defenses.
