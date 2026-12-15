# Impact Assessment Before Changing a Realm Name or URL

## 1. Renaming Can Be a Protocol-Breaking Change

A Keycloak realm is often referenced across many places: login applications, APIs validating tokens, identity providers, email systems, admin tools, and user bookmarks. The realm name can appear in the URL, and the published URL participates in the issuer identifier.

Therefore, renaming a realm or changing the identity platform's URL should not be treated like editing a UI label. Even though Keycloak retains the same users, signing keys, and database, external systems may view it as a different identity source.

For example:

```text
Before: https://sso.example.vn/realms/learning-old
After:  https://sso.example.vn/realms/learning
```

Or:

```text
Before: https://login-old.example.vn/realms/learning
After:  https://sso.example.vn/realms/learning
```

Both changes can alter the OIDC issuer. Verify the actual published value in environment metadata rather than looking only at the field edited in the UI.

This lesson builds a pre-change assessment and planning approach. The steps apply to Keycloak as a shared identity platform, independent of the language used by consuming applications.

## 2. First, Identify Exactly What You Want to Change

| Operation | Common Goal | Impact Level to Assess |
|---|---|---|
| Change display name | Change brand name or UI label | Primarily presentation; inspect themes and rendered text |
| Change technical realm name | Change identifier used in realm paths | URLs, issuer, integrations, and admin tooling |
| Change published hostname/scheme/port/base path | Migrate domain, TLS, proxy, or path structure | Can affect multiple realms and all callers |
| Migrate infrastructure while keeping public URL | Change cluster, load balancer, or backend IP | DNS, TLS, routing, data, and availability; issuer can stay stable |
| Create new realm and migrate users | Split tenant, change trust domain, or migrate settings | Identities, credentials, permissions, sessions, and reference data |

If you only want users to see a new name, evaluate the display name first. There is no need to put the entire system through an issuer change just to update a brand label.

Conversely, do not call a clone/import into a new realm "just a rename". It can create a new scope of users, clients, sessions, and identifiers, even if settings look similar to the old realm.

Also do not assume every version allows the same UI action or hostname configuration. Plans must be grounded in the exact Keycloak version, proxy setup, and actual URL publication mechanism.

## 3. OIDC: Issuer Is an Identifier Requiring Exact Matching

### 3.1. Domain and Path Carry Security Meaning

An issuer may take the form:

```text
https://sso.example.vn/realms/learning
```

For OIDC clients/APIs, the issuer is not merely an address interchangeable with any alias pointing to the same server. Scheme, hostname, port if present, and path all participate in the protocol-validated identifier.

Two URLs pointing to the same IP address do not automatically become the same issuer. Sharing certificates or signing keys does not make them equivalent either.

When the issuer changes, new tokens carry the new `iss` while APIs may still expect the old issuer. Even a validly signed token must be rejected if its issuer falls outside the API's trust policy.

Never fix this by disabling `iss` checks, accepting any realm, or dynamically fetching keys from whatever URL a token self-declares.

### 3.2. Metadata Pulls Many Endpoints Along

A discovery document can publish:

- Issuer.
- Authorization endpoint.
- Token endpoint.
- JWKS URI for verification keys.
- Logout endpoints and other protocol endpoints as supported.

Applications using discovery still need their configured issuer/discovery input updated and caches handled properly. Discovery does not mean an application automatically knows where an organization moved its hostname.

Applications hardcoding individual endpoints have even more places to update. Updating the authorization endpoint while forgetting the token endpoint can make the login screen work and then fail after callback.

### 3.3. Artifacts That Persist Across the Change

After cutover, the system may simultaneously contain:

```text
Old access tokens: iss = old URL
New access tokens: iss = new URL
Clients still caching old metadata
APIs already switched to the new issuer
Sessions and refresh tokens created prior to cutover
In-flight login transactions
```

Acceptance policies must be decided per category. Never assume old tokens automatically invalidate, nor assume they will automatically keep working.

If keys and validation policy still permit the old issuer, a locally verifying API may continue accepting old tokens up to their designed limits. If the API trusts only the new issuer, it can immediately reject unexpired tokens carrying the old issuer.

## 4. User Identifiers and Business Data

In OIDC, external identities should be keyed by the pair:

```text
(issuer, subject)
```

Suppose before the change:

```text
issuer  = https://sso.example.vn/realms/learning-old
subject = user-123
```

After the change, even if `subject` remains `user-123`, the identifier pair differs if the issuer changed. Applications keyed on this pair may treat the user as a brand-new identity unless a mapping transition is planned.

Systems to inventory include:

| Where References Are Stored | Risk If Unhandled |
|---|---|
| Learner profiles | Duplicate records created or user not found |
| Course ownership | Loss of ownership links |
| Learning history/certificates | Cannot match records to new identity |
| Tenant memberships | Users lose access or get mapped to wrong organization |
| Audit trails | Pre/post-change events appear as two unrelated entities |
| Integration accounts | Background jobs or service permissions no longer map properly |

Never use email as the sole automatic merge key. Emails can change, be recycled, or carry different verification guarantees across identity sources.

If renaming in place, some internal IDs may be preserved. If creating a new realm, importing, or switching user sources, outcomes depend on the exact workflow. In all cases, verify actual mappings; do not infer continuity merely because usernames look the same.

## 5. Inventorying Dependent Parties

Before making changes, build a table with owners and verification methods. For example:

| Group | References to Find | Responsible Person/Mechanism |
|---|---|---|
| OIDC applications | Issuer, discovery URL, endpoints, logout settings | Application team |
| APIs | Accepted issuers, JWKS cache, audience | Service/resource team |
| SAML SPs | IdP Entity ID, metadata, SSO/SLO endpoints | SAML integration team |
| External IdPs | Registered broker callbacks, metadata, trust policies | Identity integration owner |
| Infrastructure | DNS, TLS, proxies, WAF, routes, health checks | Platform team |
| Email | Action URLs, templates, pending links | Identity and mail team |
| Administration | Admin APIs, scripts, realm paths | Operations team |
| Observability | Dashboards, alerts, log queries, synthetic checks | Operations/observability team |
| Users | Bookmarks, guides, internal links | Experience owner |

Do not search only application source code. Old values can hide in environment variables, secret metadata, SaaS configurations, CI/CD scripts, support docs, themes, or another service's database.

In particular, infrequently used clients or scheduled jobs may not surface errors in the first few minutes after cutover. List them for proactive testing.

## 6. Impact on Clients, Callbacks, and In-Flight Transactions

### 6.1. Distinguishing Two Sides of Callbacks

An application's callback usually resides on the application itself:

```text
https://learn.example.vn/auth/callback
```

Changing Keycloak's hostname does not necessarily change this callback. However, the application's issuer setting, code exchange target, and trusted metadata may still need updates.

Callbacks that Keycloak uses when acting as a client to another IdP typically sit under Keycloak's URL and can be directly impacted. Do not confuse the two callback types in your plan.

### 6.2. Login Transactions Can Span the Cutover Window

A user might start at the old issuer, enter MFA, and return just as the system switches URLs. The initial transaction may hold:

- Expected issuer and client.
- Selected redirect URI.
- State, nonce, and PKCE verifier.
- Keycloak-side authentication session context.

Do not change the trust source of an in-flight transaction just because the callback arrives after cutover. The application must know which configuration owns that transaction. Depending on the plan, it can complete via a bounded legacy path or terminate and ask the user to restart.

Authorization codes are short-lived and single-use. Never forward a code to another realm's endpoint to retry, disable PKCE, or accept missing state just to rescue an in-flight login.

## 7. Impact on SAML

For SAML applications, inspect Keycloak's metadata as Identity Provider and how SPs identify the issuer.

Items potentially affected:

- IdP Entity ID, especially if tied to the realm URL.
- Single Sign-On endpoint.
- Single Logout endpoint.
- Metadata download URL and metadata refresh workflows.
- Issuer/audience settings and message verification rules.
- Signing certificates if the change coincides with key rotation.

Do not assume SPs continuously reload metadata automatically. Some systems store static configs or require controlled re-import.

In an in-flight AuthnRequest, an SP may await a response from the old entity and endpoint. Planning must consider `InResponseTo` correlation, destination/recipient checks, and actual SAML profile constraints.

Keeping the same signing certificate is not enough to ignore Entity ID or endpoint changes. Nor should any issuer be accepted simply because the signature uses a familiar certificate.

If Keycloak also brokers an upstream SAML IdP, evaluate that integration direction as well. One system can act simultaneously as an IdP to apps and an SP to another IdP, with two distinct sets of metadata/callbacks.

## 8. Impact on Identity Brokering and External Identity Sources

An OIDC broker callback often resembles:

```text
https://sso.example.vn/realms/learning/broker/provider-alias/endpoint
```

Obtain exact paths from actual configuration and deployed version. When the realm or base URL changes, external IdPs may need to allowlist the new callback.

If left un-updated, users may open the Keycloak screen yet be rejected immediately upon returning from the IdP. This error cannot be fixed by adding the application's callback into the broker callback slot.

Evaluate:

| Component | Question |
|---|---|
| OAuth/OIDC registration at IdP | Is the new callback permitted; is a transition window available? |
| Upstream SAML metadata | Do related Entity IDs/callbacks need updates? |
| Identity mapping | Do external accounts still link to the right internal users? |
| MFA policy | Are authentication assertions from the IdP still understood and accepted properly? |
| Logout | Are session termination URLs and scopes still compatible? |
| Support documentation | Will users choose the right login path after the change? |

Directory sources like LDAP may not use the realm URL in the same way, yet still require impact checks if migrating realms or recreating link configurations. Do not assume all providers are unaffected just because the LDAP hostname did not change.

## 9. Cookies, SSO, and Active Sessions

Cookies are scoped by hostname, path, and browser attributes. Consequently:

- Changing the hostname can stop browsers from sending cookies bound to the old hostname.
- Changing the realm path can affect path scope or session mechanism references.
- Changing the scheme can alter Secure/SameSite behavior and related checks.
- Having a session record in the database does not guarantee the browser can resume that session via the new URL.

Servers cannot arbitrarily copy cookies from an old domain to a new domain via configuration. Plan for users needing to re-authenticate and test the actual experience.

Also separate three conditions:

```text
Keycloak session still exists
Client still holds tokens or an app session
Browser can reuse SSO over the active URL
```

All three need not hold simultaneously. An app may continue serving from its own session until a subsequent token refresh fails. An API may accept old tokens locally while new logins are already disrupted.

Plans must decide how to handle refresh tokens, long-lived sessions, and special access types in use. Do not set transition windows based solely on the shortest access token lifespan.

## 10. Emails and Previously Issued Links

Password reset, email verification, or account action emails may contain old URLs. After a realm name/URL change, links sitting in inboxes may:

- Fail to reach the endpoint.
- Reach the server yet fail to locate the realm/path.
- Fail to complete the action due to constraints or mismatched state.
- Behave differently between old and new paths if aliases exist.

Consider action lifespans, delivery latency, and resend capabilities per process. Never promise old links will continue working solely due to an HTTP redirect.

Templates containing hardcoded URLs must also be checked. After changes, send a test email to a controlled mailbox and confirm hostname, HTTPS, path, expiration, and action completion.

Never log or catalog full action links in tracking sheets to "take inventory". Those links can carry capability to perform sensitive actions.

## 11. Infrastructure, Admin Tools, and Observability

### 11.1. Published Infrastructure

Changing a hostname or base path may require updating:

- DNS and cache/TTL plans.
- Certificates with matching names and trust chains.
- Ingress routes, proxies, and forwarding header policies.
- Firewalls/WAFs and caller allowlists.
- Health checks, synthetic checks, and load balancer settings.
- HSTS or hostname-level policies.

A proxy redirect does not rewrite the `iss` claim inside an already-signed JWT. Nor should token payloads be modified in transit to make them look like tokens from the new issuer; doing so breaks integrity and trust models.

### 11.2. Admin Tools

Admin scripts may call paths like:

```text
/admin/realms/learning-old
```

When the realm name changes, scripts can fail or target the wrong resource if unsafe fallback logic exists. Update CI/CD, provisioning, backup/export, and scheduled job configurations.

An admin hostname may be published separately in some deployments. Do not assume it always changes with the frontend URL; inventory each caller's actual config.

### 11.3. Monitoring and Investigation

Dashboards may filter by realm name, issuer, hostname, or path. After changes, new data may split under a different label, making old charts look error-free while incidents are simply filtered out.

Preserve the ability to correlate pre- and post-cutover events using timestamps and identifier mappings. Verify alerts and synthetic accounts, not just the admin UI.

## 12. Choosing a Cutover Strategy

### 12.1. Keep Public Identifiers Stable When Only Changing Infrastructure

If the goal is moving clusters or servers, keeping the public hostname and path stable can avoid an issuer change. DNS, TLS, routing, and data still need planning, yet clients do not necessarily have to switch trust sources.

This is a design choice, not an automatic capability. Confirm the new system actually publishes the same valid issuer and endpoints.

### 12.2. Cutover with a Planned Maintenance Window

For systems with moderate integration counts that can tolerate re-authentication, organize a coordinated change window:

1. Finalize configuration and test beforehand in an equivalent environment.
2. Communicate impact scope per organizational process.
3. Update Keycloak, infrastructure, and clients in the tested sequence.
4. Handle old sessions/transactions per policy.
5. Run mandatory verification checks before reopening fully.

Maintenance windows must still account for background jobs and existing tokens, not just users actively on login screens.

### 12.3. Controlled Transition Period

Some systems need to support old and new configurations for a bounded window. In that case, document clearly:

- Which endpoints remain active on the old path.
- Which issuers each API accepts.
- Old/new identity mappings and conditions preventing duplicate accounts.
- How in-flight transactions complete or restart.
- When logins/refreshes on the old path stop.
- When old trust is removed from clients/APIs.

Some requirements may call for parallel deployments or dedicated integration layers, not just adding a DNS alias. Verify compatibility with hostname settings and protocols in your version.

Never let a transition window turn into accepting every issuer indefinitely. Protocol laxness is not a migration strategy.

## 13. Why Simple HTTP Redirects Are Usually Insufficient

A redirect can guide users following bookmarks to a new page. It does not handle:

- The issuer already embedded in tokens.
- API trust configurations.
- Statically stored SAML metadata.
- Broker callbacks registered at IdPs.
- Cookies bound to the old hostname.
- `(issuer, subject)` mappings in application data.
- Code exchange or refresh requests targeting old endpoints.

For POST requests and non-browser clients, redirect handling also varies by status code and client library. Never design credential transport assuming every client follows redirects the same way.

If using redirects or aliases as part of the plan, specify which exact journeys they serve and test the exact HTTP methods/requests of those journeys. Opening a URL once in a browser does not represent every flow.

## 14. Pre- and Post-Change Verification Matrix

| Check Group | Before Change | After Change |
|---|---|---|
| Discovery | Record known issuer and endpoints | Compare precisely against expected new values |
| Fresh login | Lab user through each required flow | Callbacks, nonce/state/PKCE, and valid session |
| Existing sessions | Document expected behavior | Continues or requires re-login per policy |
| Refresh tokens | Define scope and lifespan | Old/new behavior matches plan, no surprises |
| APIs | Old and new tokens per test case | Issuer/audience/permissions validated accurately |
| Identities | Pre-migration business records | No duplicates, no mis-merges, no lost access |
| SAML | Metadata, Entity ID, and flows | Login/logout and valid message checks |
| Broker | Each active IdP | Registered callback works, account linking accurate |
| Email | Pre-change links and new emails | Policy-compliant behavior, resend path works if needed |
| Admin | APIs/scripts and permissions | Scheduled jobs execute against right realm |
| Observability | Dashboards/alerts/synthetics | No signal loss from label or URL changes |

High-privilege accounts are not needed for every test. Prepare scoped test users and clients while protecting codes, tokens, cookies, and credentials in evidence.

Updating one sample app and concluding the whole platform is ready is insufficient. Maintain an integration inventory with owners and results per protocol/journey type.

## 15. Rollback Must Account for Newly Issued State

Changing the name or URL back may not undo the entire process. While the new configuration ran, the system may have:

- Issued tokens carrying the new issuer.
- Sent emails containing new links.
- Created new sessions or login transactions.
- Created/updated identity mappings in applications.
- Changed callback registrations at IdPs or metadata at SPs.
- Recorded audit logs under the new name/URL.

The rollback plan must decide how to handle this state. If APIs revert to trusting only the old issuer, new tokens can immediately fail. If new users were created, restoring an old database backup can lose valid changes after the backup point.

Therefore, separate:

```text
Reverting URL configuration
Reverting client/API trust configuration
Reverting registrations in external systems
Handling newly generated data and mappings
Handling issued tokens, sessions, and links
```

Backups are one piece of recoverability, not an automatic fix across all layers. Before changing, test recovery procedures within appropriate scope and define abort criteria if verification fails.

## 16. Impact Assessment Record Template

A concise record can follow this structure:

```text
Change goal:
Display-only change or identifier/URL change:
Affected realms and deployments:
Issuer before/after:
Endpoints before/after:
Dependent clients/APIs/SPs/IdPs and owners:
Identity mappings requiring updates:
Policy for old tokens, sessions, and transactions:
Handling of already-issued emails/links:
Cutover sequence and transition window:
Mandatory verification criteria:
Abort criteria and rollback:
Date to decommission old URLs/trust:
```

If questions such as issuer, identity continuity, or old token scope remain unanswered, the change is not yet clear enough to execute safely. Continue inventorying and testing in a lab before touching realms serving active users.

Realm names and published URLs form part of an identity system's integration interface. Assessing impact before changes keeps trust sources accurate, preserves user links, and prevents an apparently small edit from turning into a multi-application login outage.