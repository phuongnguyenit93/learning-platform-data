# Diagnosing Sign-In Failures, Callback Errors, or Sign-In Resolvers Not Finding Users

Backstage sign-in is a coordinated chain spanning the browser, identity provider (IdP), auth backend, application configuration, and Software Catalog. A user may authenticate successfully at the IdP and still fail to enter the portal; the callback may be rejected due to redirect URI or cookie issues; a token may be valid while the sign-in resolver fails to map the identity to a User entity in the Catalog. Consequently, a "login failed" message is not enough to conclude whether the fault lies with the IdP or Backstage.

This lesson belongs to the **Troubleshooting** chapter of the **DEVOPS_BACKSTAGE** module. The module covers building a developer portal with the Software Catalog, ownership metadata, Software Templates, TechDocs, plugins, and DevOps tool integrations, alongside identity management and secure portal deployment. This lesson focuses on diagnosing sign-in flows, callbacks, sessions, and identity resolution, then restoring the proper configuration or identity data without over-granting permissions or exposing credentials.

## 1. Objectives and Diagnostic Principles

After this lesson, learners will be able to:

1. Describe the sign-in flow from the browser through the Backstage auth backend to the IdP and back to the callback.
2. Distinguish authentication, sign-in resolution, identity mapping, and authorization.
3. Diagnose redirect URI, callback URL, state/nonce, PKCE, cookie, session, and proxy header errors.
4. Inspect issuer, audience, signature, JWKS, token expiry, scope, and clock skew.
5. Analyze sign-in resolver errors when a User entity is not found or mapped to the wrong user/group.
6. Collect useful logs and traces without leaking access tokens, refresh tokens, authorization codes, cookies, or client secrets.
7. Apply minimal changes, test with representative accounts, and verify both login and post-login permissions.

**Principle:** separate each stage and identify the first hop with evidence of failure. The IdP returning success does not mean Backstage created a session. Backstage creating an identity does not mean the user has permission in every plugin. A user may exist in the Catalog while the resolver still selects the wrong entity due to mismatched email, namespace, case, or identity source.

Do not solve login errors by disabling state/nonce checks, skipping token signature verification, allowing unmapped users to sign in, or granting global admin permissions. Those workarounds mask bugs and can open authentication/authorization vulnerabilities.

## 2. Sign-In Flow Map

A typical OIDC Authorization Code flow involves these steps:

1. User clicks Sign in on Backstage.
2. Frontend asks the auth backend to initiate sign-in with a configured provider.
3. Backstage generates state, nonce, and a PKCE challenge if supported by the provider/flow.
4. Browser is redirected to the IdP authorization endpoint.
5. User authenticates and the IdP redirects the browser back to the registered redirect/callback URI with an authorization code and state.
6. Auth backend verifies state and exchanges the code for tokens at the token endpoint.
7. For OIDC, the backend verifies the ID token's issuer, audience, signature, expiration, and nonce; it may also fetch profile/user claims depending on the provider.
8. The sign-in resolver maps the provider identity to a Backstage user identity.
9. Backend creates or refreshes a Backstage session/token and the browser stores cookies per configuration.
10. Frontend uses the session to call plugin APIs, and the permission policy determines access rights.

~~~mermaid
sequenceDiagram
    participant U as Browser
    participant F as Backstage Frontend
    participant B as Backstage Auth Backend
    participant I as Identity Provider
    participant C as Software Catalog
    U->>F: Select Sign in
    F->>B: Start auth provider
    B-->>U: Redirect to authorization endpoint
    U->>I: Login / consent
    I-->>U: Redirect callback + code + state
    U->>B: Callback
    B->>I: Exchange code for token
    I-->>B: ID token / access token
    B->>B: Verify token, state, nonce
    B->>C: Resolve external identity -> User entity
    C-->>B: User entity / ownership refs
    B-->>U: Session or auth response
    U->>F: Call API with session
~~~

Not all providers use the same protocol or callback path. Plain OAuth 2.0 may not provide an ID token; SAML uses assertions and an Assertion Consumer Service (ACS); provider plugins may wrap callbacks in custom routes. Use the Network tab and actual provider config to identify the route instead of assuming the callback from a single example.

## 3. Distinguishing Authentication, Identity Resolution, and Authorization

| Stage | Question | Example Failure |
|---|---|---|
| Authentication | Did the user prove their identity to the IdP? | Wrong password, failed MFA, callback/PKCE error, invalid token |
| Sign-in resolution | Which User entity in Backstage corresponds to the external identity? | Email mismatch, entity not found, multiple entities with same email |
| Authorization | What actions is the signed-in user allowed to perform? | 403 when creating a component, reading private TechDocs, or running a template |

Common indicators:

- **401 or login loop:** inspect authentication, callback, session, and token.
- **Sign-in resolver error:** the IdP may have authenticated the user, but Backstage cannot map the identity.
- **Login succeeds, then 403:** inspect authorization, permission policy, group membership, and resource permissions.
- **Login succeeds, but owner/group is empty:** inspect the identity resolver and Catalog relationships; not necessarily an authentication failure.

Do not alter permission policies to fix a resolver bug. The resolver must establish the right identity; permissions evaluate that identity's rights in the subsequent step.

## 4. Triage: Gather Information Before Making Changes

For every report, record:

- Timestamp and timezone.
- Environment, portal URL, provider, and sign-in method.
- Affected users/groups; one user or all users?
- Browser, network/VPN, and region if relevant.
- Redirect chain, callback URL, HTTP status, and request/correlation ID.
- Last successful stage: login page load, IdP login, callback, token exchange, resolver, or post-login API call.
- Recent changes: domain, Ingress, base URL, IdP app registration, certificate, secret, resolver, Catalog user entity, or group provider.

Do not ask users to send passwords, OTPs, authorization codes, cookies, raw tokens, refresh tokens, private keys, or client secrets. HAR files and screenshots must be redacted before adding them to tickets.

### 4.1. Determine Scope

| Scope | Priority Area |
|---|---|
| All users, all providers | Backend auth plugin, portal base URL, proxy, cookies/sessions, or shared database |
| All users, one provider | Provider config, IdP app, issuer, certificate, callback registration |
| One group of users | Group/claim mapping, tenant, conditional access, or resolver rule |
| One user | User entity, email/username claim, account linking, duplicate identity |
| Login succeeds, API returns 403 | Permission policy and post-sign-in group/ownership |
| Only one browser/network | Cookie policy, third-party cookies, proxy, DNS, or client clock/state |

### 4.2. Build a Timeline of a Single Sign-In

Record milestones in sequence:

1. Click Sign in.
2. Browser receives redirect to IdP.
3. IdP completes authentication.
4. Browser receives callback redirect.
5. Auth backend receives callback.
6. Token exchange/validation completes.
7. Resolver selects User entity.
8. Session is created.
9. Frontend makes first API request.

If the IdP logs login success but no callback request reaches Backstage, focus on the redirect URI, DNS/TLS, browser policy, or proxy. If the callback reaches the backend but token exchange fails, inspect code, client authentication, PKCE, token endpoint, and system clocks. If the token is valid but the resolver fails, move to Catalog/claim mapping.

## 5. Browser DevTools: Inspecting Redirects and Cookies

### 5.1. Network Tab

Enable Preserve log, perform one login attempt, and check:

- The request initiating the auth provider.
- The authorization endpoint URL and non-sensitive query parameters.
- The redirect chain and hostname at each step.
- The callback URL, method, and HTTP status.
- The token exchange request if logged on the backend; browsers normally do not perform this step directly in a server-side flow.
- `Location` and `Set-Cookie` response headers, and whether request cookies are sent back.
- CORS, CSP, or mixed-content errors if the frontend calls a cross-origin backend.

Do not copy raw callback URLs containing authorization codes or states into tickets. Record only hostnames, paths, statuses, and parameter names; redact sensitive values.

### 5.2. Cookies and Sessions

After the callback, check whether the browser receives a session cookie and whether subsequent API requests include it properly. Check attributes:

- **Secure:** cookie is sent only over HTTPS.
- **HttpOnly:** JavaScript cannot read the cookie; this is usually intended protection.
- **SameSite:** affects whether cookies are sent during cross-site navigation; must fit the flow and browser.
- **Domain:** verify the cookie's hostname scope.
- **Path:** verify the cookie applies to API routes.
- **Expiry/Max-Age:** check for immediate expiration or clock skew.

Do not reflexively downgrade `SameSite` or remove `Secure`. First determine whether the callback is a top-level navigation or another flow, whether frontend/backend hostnames are same-site, and whether the browser blocks cookies due to policy. Choose cookie attributes according to the architecture and security guidelines of your Backstage/provider version.

### 5.3. Distinguishing Cookie Not Set from Cookie Not Sent

- No `Set-Cookie` on callback response: backend may have failed to create a session, callback errored before session creation, or cookie config is wrong.
- `Set-Cookie` present, but browser marks it blocked: inspect DevTools Issues/Network for the reason and check cookie attributes.
- Cookie saved, but API requests omit it: inspect Domain, Path, Secure, SameSite, expiry, origin, and browser privacy policies.
- Cookie sent, yet API returns 401: inspect session validation, whether backend replicas share signing/encryption keys/config, and session store if deployed.

Do not ask users to paste raw cookie values. You only need present/absent status, attributes, and the browser block reason.

## 6. Callback URLs, Redirect URIs, and Reverse Proxies

A common failure occurs when the portal is accessed over HTTPS, yet the backend constructs a callback URL using HTTP or an internal hostname. The IdP compares the redirect URI against its registered value and rejects mismatches per provider rules.

### 6.1. Exact Redirect URI Comparison

Compare four values:

1. Public portal origin/path accessed by the browser.
2. Callback URL actually generated by the Backstage auth backend.
3. Redirect URI registered in the IdP application.
4. Host/scheme/path forwarded by Ingress/proxy to the backend.

Discrepancies that frequently break flows:

- `http` vs. `https`.
- Public host vs. internal host.
- Implicit default port vs. explicit port.
- Path prefix or trailing slash.
- Different callback paths across providers.
- Staging/prod environments using the wrong client registration.
- URLs built by the proxy from untrusted forwarded headers.

Illustrative example:

~~~text
Public portal:      https://portal.example.internal
Expected callback:  https://portal.example.internal/api/auth/oidc/handler/frame
Registered URI:     https://portal.example.internal/api/auth/oidc/handler/frame
Actual callback:    http://backstage:7007/api/auth/oidc/handler/frame
~~~

In this example, the backend generates an internal HTTP URL instead of the public HTTPS URL. Inspect base URL configuration and proxy forwarded headers before changing the IdP registration. Do not register every possible URL variant just to "make it work"; keep only the exact required URI.

### 6.2. Backstage Base URL and Proxy

The configuration below illustrates only the case where frontend and backend are exposed on the same origin:

~~~yaml
app:
  baseUrl: https://portal.example.internal

backend:
  baseUrl: https://portal.example.internal
~~~

If frontend/backend use separate hostnames, or the backend sits behind a path prefix, configure according to actual topology and Backstage version. Configuration details vary across backend generations.

Check Ingress/proxy:

- TLS termination and scheme sent to the backend.
- `Host` header and forwarded host/proto.
- Whether path rewrites alter the callback route.
- Backend trusts forwarded headers only from trusted proxies.
- Direct clients cannot spoof `X-Forwarded-Host` or `X-Forwarded-Proto`.
- Callback URI in the IdP matches the public URL used by the backend.

Do not configure the backend to trust forwarded headers from every source. If the backend can be reached directly from untrusted networks, forged headers can manipulate generated URLs/redirects.

### 6.3. Provider Callback Routes

Providers may use different callback paths depending on the plugin and version. Obtain the exact path from the flow's Network tab, redacted auth backend logs, version-specific documentation, or the IdP app registration.

Verify the route is mounted on the backend and Ingress forwards the right method/path. 404 usually points to route/path mismatch; 502/503 points to upstream/service issues; 400 may relate to state, code, or validation. Read responses and backend logs before concluding.

## 7. State, Nonce, and PKCE

Flow protection parameters are not optional details to strip out when errors happen.

- **State:** binds the initial login request to the callback, preventing CSRF and forged callbacks.
- **Nonce:** binds the ID token to the authentication request in OIDC, preventing token replay.
- **PKCE:** binds the authorization code to a client/backend flow verifier, reducing the risk of stolen code reuse.
- **Authorization code:** typically short-lived and single-use; you cannot assume retrying a callback with the same code will succeed.

### 7.1. Indicators and Checkpoints

| Error | Causes to Check |
|---|---|
| State mismatch or missing state | Lost cookie/session, multiple tabs, wrong callback host, unshared state store, or browser blocking cookies |
| Nonce mismatch | ID token belongs to another flow, state/session skewed, invalid token/provider response |
| PKCE verifier mismatch | Flow started and callback handled on different sessions/instances, code verifier not persisted properly |
| Authorization code invalid/used | Callback invoked repeatedly, code expired, code already exchanged earlier |
| Callback replay/retry | Browser refreshing callback or improper proxy/client retry |

Do not disable state, nonce, or PKCE to "fix" login. If running multiple backend replicas, verify that session/state stores or cookie signing/encryption keys are configured consistently across all replicas. Consider sticky sessions only if the flow architecture truly depends on local state; prefer a shared state store or provider-supported mechanism rather than pinning all traffic to one Pod without reason.

### 7.2. Browser Refreshes and Multiple Tabs

Users may open multiple login tabs, refresh the callback page, or navigate Back/Forward onto a callback URL. A single-use authorization code may already have been exchanged in the first tab. When reused, the subsequent flow reports an invalid/used code.

Instruct users to close old login tabs and start a fresh flow only after confirming it is a callback replay case. Do not tell users to clear all browser data if only one session failed; doing so can wipe unrelated work state.

## 8. OIDC/OAuth: Issuer, Audience, Signature, and JWKS

When the callback reaches the backend but token validation fails, inspect token metadata and provider configuration. Do not log or paste raw JWTs into public tickets; JWTs can carry identifying information and bearer capability.

### 8.1. Issuer

The issuer in the token must match the issuer trusted by the provider/backend, following the IdP's normalization rules. Check:

- Issuer URL in the discovery document.
- Token `iss` claim.
- Correct tenant/realm/organization.
- Environment is not accidentally using the wrong IdP app or tenant.
- Discovery endpoint and TLS chain are reachable from the backend.

Some IdPs issue distinct issuers per tenant/realm. Do not bypass issuer checks just because two URLs "look similar."

### 8.2. Audience and Authorized Party

- `aud` identifies the client/resource the token was issued for.
- `azp` may identify the authorized party in some multi-audience ID tokens.
- Access token audience may differ from ID token audience.

Verify which token type is used at each step. Do not substitute an API access token for an ID token just because it has not expired. Do not loosen audience to a wildcard to bypass mismatches.

### 8.3. Signature, Algorithm, and JWKS

The backend verifies signatures using keys published via JWKS/discovery or provider trust configuration. When failing:

- Check whether the `kid` in the token header has a matching key in JWKS.
- Check whether the backend can reach the JWKS endpoint.
- Check whether a proxy/cache serves stale JWKS after key rotation.
- Check allowed signing algorithms vs. what the provider actually uses.
- Check certificate/key rollover and validity periods.
- Check whether multiple replicas cache different key sets.

Do not disable signature validation or permit weak algorithms as a fix. If the IdP recently rotated signing keys, verify discovery/JWKS and refresh the key cache through mechanisms supported by the library; avoid flushing all caches or restarting the entire system before scoping impact.

### 8.4. Token Expiry and Clock Skew

Check `exp`, `iat`, `nbf`, and node/container/IdP clocks. Clock drift can make tokens appear not yet valid or already expired. Use NTP/time synchronization at the infrastructure level; only configure clock tolerance within security guidelines and measured drift bounds.

Do not extend token lifetimes indefinitely or skip expiry validation to reduce errors. If tokens expire due to prolonged flows, address latency, user interaction delays, or refresh/session behavior.

### 8.5. OAuth 2.0 Is Not Synonymous with OIDC

OAuth 2.0 focuses on authorization; not every OAuth provider issues ID tokens or guarantees OIDC-standard profile claims. To identify a user, a provider may require a userinfo endpoint or dedicated profile API and corresponding scopes.

Verify what token types and claims your provider actually supplies. Do not assume every access token is a JWT or can be decoded to trust identity; opaque tokens require introspection or profile APIs per the provider contract.

## 9. SAML: ACS, Entity ID, and Signing Certificate

If Backstage uses a SAML provider or an identity broker converting SAML to OIDC, checkpoints differ from pure OIDC:

- Service Provider Entity ID / Audience.
- Assertion Consumer Service (ACS) URL.
- IdP metadata and Single Sign-On URL.
- Signing certificate and expiration.
- Assertion signature and issuer.
- NameID format and attribute mapping.
- RelayState and request correlation.
- Clock skew and assertion validity window.
- Audience restriction and recipient/destination.

The ACS URL must match the endpoint where the IdP posts assertions. A reverse proxy can cause the app to generate an internal ACS URL with the wrong host/scheme. Inspect actual metadata, SP/IdP configs, and redacted logs.

Do not accept unsigned assertions or skip audience/recipient checks to fix errors. When certificates near expiration, perform rollover with overlap supported by the IdP/SP and verify both sides trust the new key before retiring the old key.

If SAML is translated via an identity broker, pinpoint whether the failure occurs in the SAML IdP, the broker, or the OIDC provider that Backstage calls.

## 10. Sign-In Resolver: From External Identity to User Entity

This is a frequent source of confusion: the IdP authenticates the user successfully, yet Backstage cannot find an internal identity to issue a user identity.

Resolvers usually read one or more claims from the provider, then locate or resolve a User entity in the Software Catalog. Commonly used attributes include:

- Username or immutable subject identifier.
- Email/profile email.
- Display name.
- Provider account ID.
- Group/organization membership.
- Tenant- or directory-specific claims.

A User entity in the Catalog might look like:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: linh.nguyen
spec:
  profile:
    displayName: Linh Nguyen
    email: linh.nguyen@example.internal
  memberOf:
    - platform-engineering
~~~

This is an example entity; schema and naming conventions must follow your portal's catalog model. `metadata.name` is typically used in entity references, while email/profile and group relationships may serve as lookup or ownership attributes.

### 10.1. Resolver by Username

If the resolver uses username:

- Does the username claim actually exist?
- Does the claim format change across tenants/domains?
- Is case normalization consistent?
- Is the User entity name in the right namespace?
- Can usernames be reused or renamed over time?

Do not assume `preferred_username`, `upn`, `login`, or similar claims exist on every IdP. Inspect the token/profile schema returned by the provider, logging only claim names and pseudonymized values.

### 10.2. Resolver by Email

If the resolver looks up User entities by email:

- Is the email claim provided?
- Do scopes/profile APIs return email?
- Is the email marked verified by the IdP?
- Does the Catalog entity have a matching email?
- Does the email differ in case or use an alias?
- Does the user have multiple addresses or did their email change?
- Do multiple User entities share the same email?

Do not rely on unverified emails as sole proof for automatically linking sensitive accounts. Emails can change or be reassigned. For environments needing strong identity assurance, prefer immutable subject/provider IDs or governed and verified mappings.

### 10.3. Resolver Cannot Find User Entity

When the resolver reports user not found:

1. Confirm authentication and token validation succeeded.
2. Identify the actual resolver configured for the provider/environment.
3. Identify the input claim used by the resolver.
4. Check whether the User entity exists in the Catalog.
5. Check namespace, entity name, email, and profile mapping.
6. Check for catalog processing errors or entities dropped from the catalog.
7. Check provider/user/group ingestion and refresh timing.
8. Fix the mapping source or entity via identity governance workflows, then retest with a representative account.

Do not create ad-hoc User entities just to silence the error. Entities must tie to an authoritative identity source and appropriate owner.

### 10.4. Multiple Entities Match

If the resolver searches by email or non-unique attributes, multiple User entities may match. Picking the first result or falling back arbitrarily can assign wrong ownership and permissions.

You should:

- Define uniqueness rules.
- Clean up duplicates via Catalog governance processes.
- Prefer immutable provider subjects or explicit mappings where possible.
- Test zero-match, single-match, and multi-match cases.
- Audit resolver/mapping changes.

### 10.5. User Entity Exists, Yet Resolved Identity Is Wrong

A resolver might return a valid entity that belongs to someone other than the person signing in. Check:

- Which user a provider account ID maps to.
- Whether username/email claims collide.
- Whether the default namespace is right.
- Whether account linking is permitted and controlled.
- Whether the resolver falls back to a weaker claim.
- Whether ownership entity refs are built from accurate memberships.

Never automatically link two accounts merely because their display names match. Use authoritative identity sources and proper verification procedures.

## 11. Group Membership and Ownership

Once the user is resolved, Backstage may use group/ownership relationships to display owners, filter data, or evaluate permissions. This is a separate data layer from authentication.

Check:

- Does the IdP emit group claims?
- Are group claims capped or returned as overage/references?
- Do corresponding Group entities exist in the Catalog?
- Are group names/namespaces accurate?
- Does the User entity have appropriate `memberOf` relations?
- Does the group provider ingest and refresh successfully?
- Does the resolver emit the expected ownership entity refs?

Some IdPs omit full group lists from tokens when a user belongs to many groups; an API call or group provider is required instead. Verify how the actual provider represents memberships rather than assuming tokens always carry the complete list.

Never trust client-supplied group names for permissions. Group membership must originate from trusted IdP/catalog sources, and authorization policies must validate relevant resources/actions.

## 12. Provider and Resolver Configuration in Backstage

Provider configuration varies by IdP type, plugin, and backend generation. Consult documentation for your exact deployed version and compare rendered config against intended config.

A conceptual OIDC configuration might contain fields like:

~~~yaml
auth:
  environment: production
  providers:
    oidc:
      production:
        metadataUrl: https://id.example.internal/.well-known/openid-configuration
        clientId: backstage-portal
        clientSecret: AUTH_OIDC_CLIENT_SECRET
        callbackUrl: https://portal.example.internal/api/auth/oidc/handler/frame
        signIn:
          resolvers:
            - resolver: emailMatchingUserEntityProfileEmail
~~~

Provider names, resolver structures, metadata fields, and callback routes must be verified against the actual packages/versions. The snippet above illustrates common components to cross-check, not a drop-in configuration for every Backstage deployment.

### 12.1. Inspect Rendered Configuration

Cross-check:

- Does the provider key selected by the frontend match the backend provider?
- Does the environment key match the running environment?
- Does the Client ID match app registration?
- Do secret references resolve, and can Pods read them?
- Is the metadata/discovery URL reachable from the backend?
- Does the Callback URL use the right public host/scheme/path?
- Is the resolver configured under the right provider/environment?
- Were Catalog user/group entities ingested before enabling sign-in?

Do not print full configs containing secrets to logs or terminal outputs. Use config validation/secret metadata and redacted diffs.

### 12.2. Missing Resolver or Overly Permissive Fallback Resolver

If the provider authenticates users but lacks an appropriate sign-in resolver, Backstage may fail to issue the expected user identity. An overly broad fallback resolver is also risky if it allows sign-in without deterministic user mapping rules.

Clearly define:

- Who is permitted to sign in.
- Which claim serves as the authoritative identity source.
- Which User entity corresponds to that claim.
- Behavior when a user does not exist.
- Behavior on duplicate or ambiguous matches.
- How disabled/offboarded users are handled.
- How group memberships are synchronized.

Do not enable guest mode or allow-all as a fix for a production resolver unless the portal is intentionally designed for public access and the risk is approved. Guest identities do not equate to personal identities and must not inherit real user permissions.

## 13. Checking the IdP Application and Directory

### 13.1. App Registration

Verify on the IdP:

- Client/application ID matches the environment.
- Redirect URI matches strictly.
- Grant/response types suit the flow.
- Client authentication method and secret/certificate are valid.
- Allowed scopes and consent.
- Tenant/organization restrictions.
- Logout/callback URIs if used.
- Conditional access/MFA policies.

Never send client secrets over chat or tickets. If a secret is suspected compromised, rotate it per procedure and update secret references; do not simply edit config while leaving the old credential active.

### 13.2. Claims and Scopes

A resolver may need profile email, username, or groups. Check:

- Are the scopes requested and granted by the IdP?
- Are claims located in the ID token, access token, or userinfo response?
- Do claim names differ across tenants/providers?
- Are claims optional or omitted without consent?
- Do group overages or pagination omit memberships?

Do not request broader scopes than required. Add scopes only after identifying needed fields and verifying IdP policies.

### 13.3. User/Group Provisioning

If the Catalog ingests Users/Groups from LDAP, Git providers, directory providers, or other sources, check:

- Is the provider job running?
- Does the directory credential hold needed read permissions?
- Has user/group mapping changed?
- Do entity YAMLs parse and validate cleanly?
- Did entity refs change due to namespace/name normalization?
- Is the refresh interval suitable?
- Are there duplicate entities or orphaned memberships?

If the resolver depends on the Catalog while provider ingestion is failing, fix ingestion first or use governed provisioning workflows. Do not manually create duplicate User entities per login.

## 14. Checking Backend and Multiple Replicas

When some login attempts succeed and others fail, examine differences across backend replicas:

- Do replicas run the same image/version and provider config?
- Are session signing or encryption keys/secrets identical?
- Are state/nonce/PKCE verifiers stored where all replicas can access them?
- Are sticky sessions or a shared session store present as designed?
- Are node/container clocks synchronized?
- Have any Pods not received the latest config/secret revision?
- Does the load balancer route callbacks to a different backend than the one initiating the flow?

Illustrative Kubernetes status inspection commands:

~~~bash
kubectl -n backstage get pods -l app=backstage -o wide
kubectl -n backstage get deployment backstage -o yaml
kubectl -n backstage describe service backstage
kubectl -n backstage get endpointslices
kubectl -n backstage get events --sort-by=.lastTimestamp
kubectl -n backstage logs deployment/backstage --all-containers=true --since=20m --prefix
~~~

Substitute labels, namespaces, and Deployment names for your actual cluster. Before restarting or rolling out, save logs, events, image digests, config revisions, and error timestamps.

If the backend uses session/cookie encryption keys, all replicas must be configured compatibly per the active version's requirements. Do not generate unique per-Pod keys if sessions must validate on any replica. Key rotation requires an overlap/rollout plan to avoid invalidating active sessions unexpectedly.

## 15. Safe Logging and Observability for Auth Flows

Useful logs should record just enough metadata to correlate the flow:

- Provider and environment.
- Request/correlation ID.
- Auth phase: start, callback, token exchange, validation, resolver, session.
- Error category/code and HTTP status.
- Permitted issuer/tenant identifier.
- Claim name used; values can be pseudonymized.
- Resolved User entity ref when permitted to log.
- Duration of each step and dependency latency.
- Resolver outcome: matched, not found, ambiguous, disabled.

Do NOT log:

- Passwords, OTPs, MFA recovery codes.
- Authorization codes.
- Raw ID/access/refresh tokens.
- Session cookies or CSRF/state secrets.
- Client secrets/private keys.
- Full SAML assertions.
- Raw profiles/claims containing unnecessary PII.

### 15.1. Recommended Metrics

| Metric | Purpose |
|---|---|
| Sign-in attempts | Track login initiation rate |
| Callback success/failure | Detect callback failures |
| Token exchange latency/error | Separate IdP/network from resolver |
| Token validation failure by category | Issuer/audience/signature/expiry |
| Resolver matched/not-found/ambiguous | Detect Catalog mapping issues |
| Session creation/refresh failure | Backend cookie/session health |
| Login success by provider/environment | Isolate provider-specific issues |
| 401/403 after sign-in | Separate auth from permissions |
| IdP/JWKS/discovery availability | Track auth dependencies |

Avoid metric labels with user IDs, emails, tokens, or unbounded claim values; they introduce privacy risks and high cardinality. Use provider, environment, error category, and release version.

### 15.2. Tracing a Single Login

An ideal trace links:

- Browser start request.
- Auth backend callback.
- Token endpoint request.
- JWKS/discovery fetch if it occurs.
- Resolver/catalog lookup.
- Session creation.
- First API request.

If the IdP does not support trace context propagation, record backend request IDs and timestamps/IdP event correlation IDs safely. Do not assume all external systems share the same trace.

## 16. Remediation Workflows by Failure Type

### Case A — Redirect URI Mismatch

1. Obtain the actual callback URL from redacted browser/backend logs.
2. Compare it against the callback URI in the IdP app registration.
3. Check base URL and forwarded headers.
4. Check Ingress host/scheme/path rewrites.
5. Fix the side evidenced to be wrong; do not add wildcard redirects.
6. Test login in a fresh browser and confirm callback succeeds.

### Case B — Callback Reaches Backend, but State/Nonce/PKCE Fails

1. Identify which provider/environment started the flow.
2. Check cookies/sessions and whether the browser blocks cookies.
3. Verify multiple replicas share state/session/keys as designed.
4. Check if the callback was replayed or the authorization code was already consumed.
5. Check clocks and proxy routing.
6. Initiate a new flow once the cause is cleared; never disable state/nonce/PKCE.

### Case C — Token Validation Fails

1. Identify token type: ID token, access token, or opaque token.
2. Check issuer, audience, expiry, and authorized party.
3. Check JWKS/discovery reachability and key rotation.
4. Check algorithm, signature, and clock skew.
5. Cross-check IdP app/tenant against environment.
6. Adjust trust configuration only after verifying official metadata.

### Case D — Resolver Cannot Find User

1. Confirm token/profile validation passed.
2. Identify the resolver and input claim.
3. Confirm the claim is granted under requested scopes.
4. Locate the User entity via authoritative data sources.
5. Check entity ref, namespace, email/username, and Catalog processing.
6. Check for duplicate/ambiguous matches.
7. Fix mapping or ingestion, then test with a representative user.

### Case E — Login Succeeds, but API Returns 403

1. Confirm User entity and identity refs.
2. Check the permission decision for the action/resource.
3. Check group membership and ownership relationships.
4. Check policy rules and plugin resource references.
5. Grant minimal permissions; test both allowed and disallowed users.

## 17. Safe Recovery and Change Sequencing

A recovery plan should follow:

1. **Contain:** if many users cannot sign in, determine whether an approved fallback provider is available; do not enable guest/allow-all.
2. **Preserve:** save logs, request IDs, IdP event IDs, image digests, and config revisions.
3. **Classify:** distinguish redirect, callback/state, token validation, resolver, session, or authorization errors.
4. **Change:** modify only configuration or mapping evidenced to be faulty.
5. **Test:** test with one representative user, one user outside allowed groups, and one user with required group memberships.
6. **Verify:** check session, Catalog API, plugin pages, and post-login permissions.
7. **Observe:** monitor login, callback, resolver, and 401/403 rates.
8. **Document:** record the change, operator, timestamp, outcome, and residual risks.

### 17.1. When to Roll Back Config

Config rollback is appropriate when a new revision introduces errors and the prior revision remains compatible with the current IdP, domain, certificates, keys, and user mappings. If the IdP has already rotated signing certificates or revoked an old secret, never reinstate revoked credentials just to make an old config run. Create a recovery revision using active endpoints/keys/secrets compatible with the backend.

### 17.2. Do Not Roll Back Everything at Once

Simultaneously changing callback URLs, cookie policies, resolvers, and group mappings obscures which change resolved the incident and risks introducing new permission bugs. Make one observable change at a time unless a tested recovery procedure requires an atomic update.

## 18. Practice Scenarios

### Scenario A — IdP Login Succeeds, Callback Reports Redirect Mismatch

**Symptom:** users authenticate and complete MFA at the IdP, then receive an invalid redirect URI error.

**Tasks:**

1. Collect redacted callback host/scheme/path.
2. Compare actual callback, Backstage base URL, and registered URI.
3. Inspect forwarded host/proto and Ingress rewrites.
4. Propose the minimal change.
5. Verify sign-in after the change.

**Expected deliverable:** pinpoint the wrong value and provide evidence that callback URIs match; no wildcard redirects used.

### Scenario B — Only One Group of Users Hits Resolver Not Found

**Symptom:** Platform staff can sign in; staff from a team recently migrated to a new tenant get "User entity not found" from the resolver.

**Tasks:**

1. Identify username/email/subject claims for both groups (using pseudonymized data only).
2. Check IdP scopes and profile responses.
3. Check Catalog User entities and namespaces.
4. Check provider ingestion/group sync.
5. Check for duplicate emails or username collisions.
6. Propose mapping backed by an authoritative identity source.

**Expected deliverable:** resolver matches the right user without linking by display name or creating duplicate users.

### Scenario C — Login Succeeds, Scaffolder Returns 403

**Symptom:** users sign in and browse Catalog, yet creating a component via template is rejected.

**Tasks:**

1. Determine whether authentication succeeded.
2. Identify the API/action returning 403.
3. Inspect User entity, group membership, ownership, and permission policy.
4. Compare an authorized user vs. an unauthorized user.
5. Fix policy on the exact resource/action and run negative tests.

**Expected deliverable:** authorized users can create components; users outside the group remain denied.

### Scenario D — Some Pods Accept Callbacks, Others Report State Mismatch

**Symptom:** login becomes intermittent after scaling the backend from two to four replicas.

**Tasks:**

1. Compare image/config/key revisions across Pods.
2. Identify where state/nonce/PKCE verifiers are stored.
3. Check session cookie signing/encryption keys and session store.
4. Correlate callback requests with the Pods handling callbacks.
5. Propose a consistent state/session solution.

**Expected deliverable:** explain differences across replicas and verify stable flow through the load balancer.

### Scenario E — OIDC Signing Key Rotated

**Symptom:** after the IdP rotates signing keys, some backend replicas report `kid` not found in JWKS.

**Tasks:**

1. Check discovery/JWKS from the backend's actual network.
2. Compare key sets and caches across replicas.
3. Verify token issuer, `kid`, and algorithm.
4. Refresh the key cache via library-supported mechanisms.
5. Verify new tokens validate signatures cleanly without disabling signature validation.

**Expected deliverable:** all replicas acquire the current key set and signature errors stop.

## 19. Sign-In Acceptance Checklist

### Flow and Callback

- [ ] Provider/environment is right.
- [ ] Actual redirect URI matches app registration.
- [ ] Public base URL, scheme, host, and path are accurate.
- [ ] Ingress forwarded headers are trusted only from appropriate proxies.
- [ ] State, nonce, and PKCE are persisted and verified.
- [ ] Authorization codes are not retried/replayed.
- [ ] Callback route is mounted and routed to the right backend.

### Token and Session

- [ ] Issuer, audience/authorized party, and token type are right.
- [ ] Signature, algorithm, and JWKS are verified.
- [ ] Token expiry and clocks are synchronized.
- [ ] Cookie Secure/HttpOnly/SameSite/Domain/Path attributes are appropriate.
- [ ] Backend replicas have compatible keys/session state.
- [ ] No raw tokens/cookies/secrets appear in logs.

### Identity Resolution

- [ ] Resolver is configured for the right provider/environment.
- [ ] Input claim actually exists with proper scopes.
- [ ] User entity exists in the Catalog.
- [ ] Namespace/name/email/username mapping is consistent.
- [ ] No ambiguous or duplicate identities exist.
- [ ] Group memberships and ownership refs come from the right source.
- [ ] Non-existent users are denied per defined policy.

### Authorization and Operations

- [ ] Authentication and authorization are tested independently.
- [ ] Authorized and unauthorized users produce expected outcomes.
- [ ] Permissions were not overly broadened to work around login errors.
- [ ] Dashboards track callback/resolver/session metrics.
- [ ] Runbook, owner, and recovery plan exist.
- [ ] Post-recovery verification ran across representative plugins.

## 20. Auth Incident Record Template

~~~text
Incident ID:
Environment / portal URL:
Provider / tenant:
Start time / detected time:
Affected users / groups:
Browser / network / region:
Auth phase last succeeded:
  - Sign-in start:
  - IdP authentication:
  - Callback:
  - Token exchange/validation:
  - Sign-in resolver:
  - Session creation:
  - First API request:
HTTP status / error category:
Callback host/path (values redacted):
Request ID / IdP event correlation ID:
Issuer / audience metadata (no raw token):
Resolver name / claim key (claim value pseudonymized):
Catalog User entity ref (if known):
Backend pod / image / config revision:
Evidence:
Recent changes:
Fact:
Hypothesis:
Recovery action / revision:
Post-recovery verification:
Residual risk / owner:
~~~

Keep facts and hypotheses clearly separated. For example, "IdP event reports authentication success" is a fact; "proxy alters callback scheme" remains a hypothesis until the actual callback URL is verified. Never include raw tokens, assertions, cookies, authorization codes, or client secrets in the incident record.

## 21. Completion Criteria

Learners complete the lesson when they can:

- Diagram and explain the sign-in flow from browser to IdP, callback, backend, and resolver.
- Pinpoint the last successful stage from Network tab and logs.
- Diagnose redirect URI/callback, state/nonce/PKCE, cookie/session, and token validation failures.
- Distinguish OIDC, OAuth 2.0, and SAML at troubleshooting checkpoints.
- Map external identities to User entities using authoritative claims.
- Handle missing users, duplicates, or missing group mappings.
- Distinguish resolver failures from authorization 403s.
- Execute controlled recovery without disabling security checks or exposing credentials.
- Document incident notes with evidence, recovery revisions, and verification results.

## 22. Key Takeaways

Backstage sign-in is a pipeline spanning redirect, callback, token validation, sign-in resolver, session, and authorization. Identify the last successful stage, reconcile callback URLs with proxy/base URLs and IdP registrations, verify state/nonce/PKCE, cookies, and issuer/audience/signature/JWKS, and only then investigate the resolver and Catalog identity.

If the IdP authenticates the user yet the resolver cannot find them, check authoritative claims, User entities, namespaces, email/username, and group ingestion. If login succeeds yet APIs return 403, inspect the permission policy separately. Preserve security checks, never rely on allow-all or broad admin access as a fix, and never log raw tokens/cookies/secrets. Only conclude recovery once users sign in, resolve to the right identity, and can perform permitted operations accurately.
