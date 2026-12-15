# Context-Based Provider Selection and Login Hints

A single realm may connect multiple identity providers: corporate IdPs, partner IdPs, and social login services. Showing every button to everyone makes it easy for users to pick the wrong account. Always redirecting straight to one IdP can trap users from other organizations or those needing to switch accounts.

**Login routing** is the process of selecting an appropriate journey from available context. Context may be a customer-specific landing page, a chosen organization, a valid invitation, or user-supplied input. Keycloak supports mechanisms like default IdPs and client-provided provider hints; products must combine them with account and tenant policies.

This lesson belongs to the **Identity brokering** chapter of `SECURITY_IDENTITY_ACCESS_MANAGEMENT_KEYCLOAK`. The content focuses on protocols and shared security design, independent of Java, Spring, or application frameworks.

## 1. Choosing a Login Path Differs from Granting Permissions

Three decisions must be separated:

| Decision | Question | Example |
|---|---|---|
| Routing | Where should the user be directed? | Route visitors of Company A's portal to IdP A |
| Authentication | Which identity was verified and how? | Subject verified by IdP A with contract-defined assurance |
| Authorization | What may that identity do in this scope? | Only members of A may view A's internal courses |

Someone directed to IdP A is not guaranteed to log in successfully. Logging in successfully at IdP A does not prove they can enter every resource in tenant A either.

Login hint mechanisms reduce clicks and confusion. They should not serve as authorization proof, because parameters from a browser can be altered.

```mermaid
flowchart LR
    A[Request context] --> B[Choose login journey]
    B --> C[Keycloak and IdP authenticate]
    C --> D[Check identity and account conditions]
    D --> E[Application checks tenant and permissions]
    E --> F[Permitted resources]
```

## 2. Context Sources and Trust Levels

Not all signals carry equal weight.

| Signal | What Can It Be Used For? | Limitation |
|---|---|---|
| Tenant resolved by backend from portal config | Select candidate IdPs for the tenant | Still must authenticate user and membership |
| Validated invitation | Identify organization and onboarding journey | Must bind to recipient and invite policy |
| User selects organization in UI | Suggest where to log in | Selection does not prove membership |
| Newly entered email or username | Look up identity-first journey | Does not prove ownership of that value |
| Previously used provider | Reduce friction on familiar devices | May be wrong when switching people or tenants |
| URL query parameter | Carries client or user choice | Not trustworthy authorization data |
| IP or device attributes | Supplementary risk signal | Not proof of identity or membership |

For example, `https://a.learn.example.com` can help the backend locate tenant A's configuration. However, systems must process hostnames and proxy headers using trusted configurations, never using an arbitrary externally supplied header to select realms or tenants.

Similarly, an email ending with Company A's domain can hint at IdP A, yet cannot grant membership rights. Users can type any string prior to authentication.

## 3. Ways to Select an IdP in Keycloak

### 3.1. User Selects on the Login Page

This is the direct approach: the login page displays appropriate choices and the user picks a provider. It works well when no reliable context exists or when a realm serves diverse audiences.

Button labels should make sense to users, such as **Company A Account**, rather than just a technical alias. If multiple methods lead to the same account, design account linking and recovery so users do not create unintended duplicate records.

Avoid displaying too many buttons simply because the realm holds many providers. Journeys can be split per application portal or organization, yet access controls must still stand independent of the UI.

### 3.2. Default IdP via Identity Provider Redirector

Keycloak has the **Identity Provider Redirector** authenticator in the browser flow. Setting **Default Identity Provider** to an appropriate alias redirects to that provider instead of always showing the generic form. Documentation notes that if the configured provider is not found, it falls back to the login page. [Keycloak Default Identity Provider](https://www.keycloak.org/docs/latest/server_admin/#_default_identity_provider).

When using this approach, verify the active flow and realm or client bindings. Do not edit an unused flow and conclude the feature does not work.

A default IdP fits well when an application group primarily uses one identity source. In realms serving multiple organizations, a global default easily sends users to the wrong place or creates loops back to the same provider.

### 3.3. Client Hints via `kc_idp_hint`

With OIDC, clients can add `kc_idp_hint` to the authorization request. Its value is a provider alias in the realm, for example:

```text
kc_idp_hint=corporate-a
```

Identity Provider Redirector handles this hint. Hints can override the default selection; an empty value can suppress the automatic redirect of that default mechanism. [Client-suggested Identity Provider](https://www.keycloak.org/docs/latest/server_admin/#_client_suggested_idp).

Distinguish two cases:

```text
Do not send kc_idp_hint
→ let configuration and flow decide

Send kc_idp_hint=
→ request skipping the default redirect under this mechanism
```

An empty value does not disable every other authenticator, SSO session, or organization mechanism. Test the behavior of the full deployed flow.

`kc_idp_hint` is a Keycloak-specific mechanism. Do not treat it as a standard SAML parameter or assume other authorization servers understand it.

## 4. `login_hint` and `kc_idp_hint` Answer Two Different Questions

| Parameter or Option | Primary Meaning | Cannot Do By Itself |
|---|---|---|
| `kc_idp_hint` | Suggests provider via Keycloak alias | Prove that provider actually authenticated or granted tenant rights |
| `login_hint` | Suggests user identifier info for login | Prove user owns the email/username |
| `prompt=login` | Requests re-authentication per OIDC | Auto-pick the right provider or guarantee MFA |
| `max_age` | Limits requested authentication age | Determine membership or token lifetimes |
| Organization context | Supports org-specific flows and policies | Replace validating outcomes and resource permissions |

Per OIDC, `login_hint` is a hint about the user the client wishes to log in. It can help pre-fill forms or select accounts depending on the provider, yet it is not a credential. [OpenID Connect Core: Authentication Request](https://openid.net/specs/openid-connect-core-1_0.html#AuthRequest).

For example:

```text
kc_idp_hint=corporate-a
login_hint=linh@a.example
```

This request can help route Linh to IdP A and reduce re-typing her username. It does not prove Linh's identity, link accounts, or grant access to A's data.

Forwarding login hints upstream also depends on provider type and config. Do not assume a hint accepted by Keycloak is handled identically by every OIDC, SAML, or social provider.

## 5. Integration Example Using the JavaScript Adapter

The snippet below assumes the Keycloak JavaScript adapter is properly initialized. `route` is a journey selection resolved by the application from its own configuration; it only assists the login experience.

```javascript
async function startOrganizationLogin(keycloak, route) {
  await keycloak.login({
    idpHint: route.idpAlias,
    redirectUri: "https://learn.example.com/oidc/callback"
  });
}
```

The adapter option is `idpHint`, while the protocol parameter name is `kc_idp_hint`. The adapter also provides `loginHint` for user hints. [Keycloak JavaScript Adapter Documentation](https://www.keycloak.org/securing-apps/javascript-adapter).

If a button to try other methods is needed in an appropriate journey:

```javascript
async function showOtherLoginMethods(keycloak) {
  await keycloak.login({
    idpHint: "",
    redirectUri: "https://learn.example.com/oidc/callback"
  });
}
```

Test this button with actual configuration because SSO sessions or organization flows can still affect final behavior.

Never take an arbitrary IdP URL from a query parameter and redirect the browser straight there. Applications should select aliases from configured providers, initiate via Keycloak's supported protocol, and let OIDC libraries manage transactions, state, nonce, PKCE, and proper callbacks.

Callbacks are fixed registered addresses or tightly controlled sets. Post-login return paths should be stored within the application transaction and validated separately; never put an arbitrary `returnTo` directly into the redirect URI to create an open redirect.

## 6. Designing an Application Routing Table

When needs go beyond one default IdP, define an explicit decision table. The table below is a product design, not a built-in Keycloak configuration:

| Context | Suggested Provider | Behavior When Unresolved | Final Access Condition |
|---|---|---|---|
| Company A internal portal | `corporate-a` | Show support error or allow re-selection per policy | Confirmed member of A and app permissions |
| Partner B portal | `partner-b` | Preserve context B and guide suitable login | Confirmed allowed member/guest of B |
| Public learning site | Unselected | Display learner login methods | Permissions for requested course |
| Valid invitation to A | Per invite policy | Process invite instead of switching tenants | Valid invite, account, and membership |
| Admin area | Policy-approved providers | Do not relax requirements when IdP fails | Admin permissions and required assurance level |

An illustrative decision order:

```text
1. Resolve verified application or organization context.
2. Identify candidate provider set configured for that context.
3. Consider explicit user selection if within the valid set.
4. Use email hint or prior choice to assist UX.
5. If multiple options remain, let the user choose.
6. After login, verify identity and permissions against stored context.
```

This is not a default priority order applying to every Keycloak flow. When combining redirectors, organization flows, and client-specific flows, document actual execution order and avoid conflicting routing sources.

### 6.1. Distinguish "Hint" and "Requirement" in Policy

If the goal is purely reducing clicks, users can pick another method and the system applies normal permissions.

If the goal is accepting only one authentication source for sensitive features, enforce conditions server-side and verify appropriate authentication evidence. A client sending `kc_idp_hint=corporate-a` does not prove corporate A was used.

Conditions should be stated clearly, e.g., "must be a member of A with accepted authentication level." Often the real condition is not an IdP name, but assurance, account state, and tenant rights. Avoid tying simple rules to an alias if it fails to reflect the security requirement.

## 7. Email-Based Routing and Organizations

### 7.1. Identity-First Requires a Discovery Step First

Identity-first journeys typically ask for email or username before asking for credentials. The system uses that info to locate organization context and appropriate login methods.

For example:

```text
User enters linh@a.example
→ look up domain in governed config
→ identify A's candidate journeys
→ authenticate at appropriate place
→ check results and membership
```

Never send passwords to an application just to pick an IdP. The routing step only needs enough info to choose a journey; credentials must be handled where authentication is designed to occur.

### 7.2. Use Organizations Feature Where Appropriate

Keycloak Organizations supports organization-scoped and identity-first journeys. Method selection also depends on domain configuration, provider links, memberships, and user credentials. Routing details have changed across versions; consult documentation matching your deployed version. [Organizations and member authentication](https://www.keycloak.org/docs/latest/server_admin/#_organizations).

Do not describe an email map table in JavaScript as if it were Organizations configuration. When using the built-in feature, manage contexts and providers in the corresponding configuration sections. When using a custom product resolver, explicitly document boundaries and contracts with Keycloak.

Questions to answer:

- How many domains and providers does one organization have?
- Can users belong to multiple organizations?
- How are guests using personal emails onboarded?
- Do users with local credentials follow a different path from newcomers?
- When domains do not match, show options or stop within current context?
- When providers are shared across organizations, how are membership and scope controlled?

Do not assume one domain always maps 1:1 to one IdP in every architecture. An enterprise may own multiple domains, a provider may serve multiple customers, and a person may belong to multiple organizations.

### 7.3. Domains Only Assist Resolution

Entering `linh@a.example` does not prove membership in A. Even verifying a mailbox on domain A does not automatically make someone an admin of A.

Membership may be granted via invitations, provisioning, or approved onboarding policies. If a configuration auto-onboards members based on IdP and domain, that is a membership-granting policy requiring separate verification—not an inevitable consequence of routing.

## 8. SSO Sessions Can Alter Expected Behavior

A common mistake is when a user holds a Keycloak session from provider X, the application hints provider Y, and assumes the user just authenticated at Y.

Flows can reuse existing sessions per configuration. A new authorization request does not prove fresh active authentication occurred upstream. Therefore, test at least three states:

1. No sessions at Keycloak or upstream.
2. Existing Keycloak session for the right or wrong account relative to current context.
3. No Keycloak session, while upstream still holds SSO.

If an operation requires fresh authentication, use appropriate recency requests and policies, then verify returned evidence. If higher assurance is needed, design step-up; an IdP hint does not replace that requirement.

Applications must validate issuer and subject from valid OIDC results while matching stored tenant context. In re-authentication journeys for existing accounts, never use email or display name to equate a new account with the old one.

If needing to know the login source, rely only on data provided by Keycloak through trusted configuration and validated by the application in valid results. Never read back the initial `kc_idp_hint` and store it as "authenticated provider." Provider metadata also does not prove upstream performed active authentication most recently.

## 9. Re-Selection UX, Errors, and Privacy Protection

### 9.1. Provide an Escape Hatch from Wrong Selections

Users may share devices, switch companies, or pick the wrong account. Journeys should offer a way to go back and choose another organization or method while preserving a valid target page.

If an application remembers the last provider via cookies or browser storage, treat it as a UX preference—not authoritative membership data. Provide ways to clear or switch selections, especially on shared devices.

A "choose another method" button must avoid loops: returning to the application only to auto-apply the exact previous choice again. Distinguish initial automated routing from explicit user requests to switch methods.

### 9.2. Fallbacks Must Have Policies

Do not conflate errors:

| Scenario | Handling to Design |
|---|---|
| Alias does not exist | Detect misconfiguration; optionally allow re-selection per context |
| Provider disabled | Do not treat as normal IdP to proceed with |
| Provider unresponsive | Clear message and support path; keep security conditions intact |
| User denies login/consent | Comprehensible termination allowing intentional retry |
| Valid login but not tenant member | Deny target resource; do not alter membership based on hint |
| Session already active for another account | Apply account-switching policy instead of mixing data |

For features requiring corporate authentication, never fall back to social login and drop requirements when the corporate IdP fails. Fallback methods are allowed only if covered by approved policies and testing.

### 9.3. Limit Information Disclosure

Emails in URLs can appear in browser history or observability telemetry if mishandled. Send login hints only with clear purpose; never put credentials, tokens, or other sensitive data into hints.

Identity-first pages can also leak accounts, memberships, or domain–organization links through differing error messages. Review wording, redirects, status codes, and rate limits on public endpoints.

A domain being routed is system policy metadata, not an API for enumerating every account under that domain.

## 10. Example: One Realm Serving Three User Groups

Realm `learning` serves Company A, Partner B, and individual learners. There are three aliases: `corporate-a`, `partner-b`, and `social-public`.

Intended design:

- Visitors to A's portal receive `corporate-a` as a hint.
- Users opening B's resources stay in context B and follow B's journey for eligible members or guests.
- Individual learners on the public site pick methods meant for them.
- Applications verify resource permissions after authentication, even if users tamper with hints.

A flawed design:

```text
URL has tenant=A and kc_idp_hint=corporate-a
→ after callback, set session tenant to A
→ allow reading A's data
```

A better design stores the resolved request context in the transaction, handles OIDC with an appropriate library, and checks A membership from a trusted source. If a user logs in via another method yet fails A's policy, they still cannot read A's data.

This lets the system optimize UX without trusting a routing parameter as access permission.

## 11. Routing Test Suite

| Scenario | What to Verify |
|---|---|
| No hint, no session | Applies default or selection screen per design |
| Valid hint | Reaches right provider and preserves transaction |
| Empty hint | Skips default redirect per configured mechanism; no loops |
| Nonexistent or disabled hint | Does not weaken access conditions during fallback |
| Tamper hint from A to another provider | Gains no permissions for A from initial parameter |
| Tamper tenant or untrusted Host header | Does not switch to unauthorized context or config |
| Unmatched email domain | Clean continuation path for guests and public users |
| User belongs to multiple organizations | Selects proper context and resource permissions |
| Guest uses personal email | Not wrongly forced onto inviting org's domain |
| Existing Keycloak session from another provider | Does not infer the new provider authenticated |
| Existing session from another account | Does not bind data or results to wrong account |
| Upstream has SSO, Keycloak does not | Recency and assurance meet policy when required |
| User clicks back or opens multiple tabs | State and context do not bleed across transactions |
| Provider fails or user cancels | Controlled behavior without lowering security bars |
| Provider hidden from UI | Policy still holds if someone requests alias directly |
| Keycloak upgrade or flow edit | Redirector/organization flow order remains as expected |

Log routing decisions and outcomes by transaction ID, context, and alias where needed. Never put authorization codes, tokens, or full URLs containing sensitive data into routine logs.

The exercise is to write a decision table for the three groups above, then mark each input as trusted data, a hint, or unverified data. Next, tamper sequentially with hints, tenants, and session states in a test environment. The design passes when users still get a clear journey while resource access comes solely from verified identities and policies.
