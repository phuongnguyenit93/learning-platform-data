# HTTPS Requirements and Realm Security Settings

## 1. A Secure Realm Requires Multiple Layers of Control

Keycloak manages passwords, SSO sessions, authentication codes, tokens, and account recovery actions. When configuring a realm, you must protect the transport path, how browsers handle login pages, and how the system responds to anomalous login behavior.

Settings do not reside at the same layer:

| Layer | Examples | Scope of Responsibility |
|---|---|---|
| Connection infrastructure | TLS certificates, HTTPS listeners, reverse proxies | Establish and protect transport hops |
| Realm policies | Require SSL/HTTPS, login policies, brute-force protection | Define acceptance and handling conditions within the realm |
| Client | Redirect URIs, Web Origins, allowed flows | Constrain each integration |
| Applications and APIs | Token validation, resource permissions, app session cookies | Protect systems consuming Keycloak |

Enabling a realm's HTTPS requirement does not automatically create a TLS certificate. Nor does a valid certificate automatically configure brute-force protection or restrict redirect URIs. This lesson focuses on realm settings and how they coordinate with infrastructure, independent of any specific application language or framework.

## 2. What Does HTTPS Protect in a Login Flow?

In a typical OIDC flow, sensitive data appears across multiple hops:

```text
Browser → Keycloak: credentials and cookies
Browser → Application: callback response
Application/Client → Keycloak: code exchange, token refresh
Client → API: access token
```

TLS helps protect confidentiality and integrity in transit, while allowing the caller to verify the identity of the target service. Missing TLS on one critical hop can expose credentials even when other hops use HTTPS.

A realm has policies requiring secure connections for relevant operations, but design must consider the entire flow. Application callbacks, APIs, or SMTP are not automatically protected just because the realm enabled Require SSL.

Never work around certificate errors by disabling hostname verification or accepting all certificates on the client side. Doing so allows data to be encrypted to an unverified endpoint.

## 3. Distinguishing Actual TLS from the `sslRequired` Policy

### 3.1. TLS Is a Capability of Endpoints and Network Paths

To provide an HTTPS endpoint, a component must actually terminate or handle TLS:

- Keycloak holds the certificate and key directly and serves HTTPS.
- Or a reverse proxy/load balancer terminates TLS on the user-facing side.
- Or a proxy terminates TLS and establishes another TLS hop to Keycloak.

Certificates, private keys, listening ports, DNS, and caller trust are infrastructure/server configurations. They are not created merely by changing a field in a realm.

### 3.2. `sslRequired` Is a Realm Policy Condition

In realm configuration, this field is typically represented as `sslRequired`; in the UI it may appear as Require SSL or an equivalent label.

Three familiar options are:

| Option | General Meaning | Notes to Keep in Mind |
|---|---|---|
| `none` | The realm does not enforce secure connections via this check | Suitable only for clearly bounded development scenarios; does not protect HTTP traffic |
| `external` | Requires secure connections for requests classified as external | Requires understanding how Keycloak determines request context and address, especially behind proxies |
| `all` | Requires secure connections for all requests within the policy check scope | Proper HTTPS and proxy context must be ready before applying |

UI names and locations may vary by version. In APIs/exports, string values are usually lowercase as shown in the table; verify the schema and behavior of your deployed version.

Example representing one choice:

```json
{
  "sslRequired": "all"
}
```

This JSON snippet illustrates the field only, not a full realm configuration or an instruction to replace other fields with a minimal payload.

### 3.3. This Policy Is Not a Global HTTP Redirector

Do not interpret `all` as "every HTTP URL automatically returns a 301 to HTTPS". Depending on the endpoint and check layer, non-compliant requests may be rejected, and certain resources are not valid tests for login policy.

If you want to force all public access to HTTPS or block HTTP, configure the listener/proxy accordingly. Observing a static file or metadata still responding over an HTTP path is not sufficient to conclude authentication operations are allowed the same way.

Conversely, seeing a proxy redirect HTTP to HTTPS does not prove the realm is configured properly. Both layers must be verified independently.

## 4. Why the `external` Option Needs Careful Understanding

Keycloak may classify certain loopback or private network addresses as non-external under the deployed version's mechanism. This should not be interpreted as a business rule stating "everyone inside the company is safe using HTTP".

The address Keycloak sees may be:

- The user's address when accessed directly.
- The proxy's address if proper forwarding mechanisms are not configured.
- The address extracted from forwarding headers if the system is configured to trust that source.

If all public requests reach Keycloak through a proxy with a private IP, how the proxy is configured directly affects the context evaluated by the server. Do not rely on defaults or guess from network diagrams.

For a public identity service intended to accept HTTPS only, enforce explicit policies at both the ingress layer and the realm rather than relying on assumptions about "internal" addresses. Special isolation requirements must be tested against the exact version and actual traffic path.

## 5. Coordinating with a Reverse Proxy Without Trusting Arbitrary Headers

### 5.1. A Common TLS Termination Topology

```mermaid
sequenceDiagram
    participant B as Browser
    participant P as Trusted Reverse Proxy
    participant K as Keycloak
    B->>P: HTTPS to sso.example.vn
    P->>P: Verify route, sanitize/process incoming headers
    P->>K: Forward per internal configuration
    Note over P,K: Scheme/host context passed via configured mechanism
    K->>K: Evaluate public URL and realm policy
    K-->>P: Authentication response
    P-->>B: Response over HTTPS
```

If the proxy calls HTTP on the internal hop, Keycloak may need configuration to understand the original request was HTTPS via a supported proxy mode. This does not mean the internal hop is automatically encrypted; protection of that hop must be decided separately.

`sslRequired=all` does not directly measure whether every byte across every physical hop traversed TLS. It evaluates requests in the context available to the server. Hence, the trustworthiness of proxy configuration is part of the policy.

### 5.2. Forwarding Headers Must Come from Trusted Sources

Headers such as `Forwarded` or `X-Forwarded-*` can describe the upstream scheme, host, and address. They carry security meaning only when:

- Keycloak is configured to use the deployment's exact header mechanism.
- The proxy strips or overwrites headers per policy rather than passing spoofed values from external clients verbatim.
- Only intended paths and sources can reach the corresponding internal listener.
- Trusted proxy source settings are applied per version capabilities.

Never allow a direct HTTP request to self-declare `X-Forwarded-Proto: https` and be treated as a secured connection. Nor should login/recovery links be constructed from an arbitrary hostname supplied by a client.

### 5.3. Public Hostname Must Be Consistent

Example published address:

```text
https://sso.example.vn/realms/learning
```

Keycloak must publish issuers, endpoints, and links matching that address. If users access via HTTPS yet callbacks or emails are generated as `http://keycloak-internal:8080/...`, fix the hostname/proxy configuration rather than weakening realm policy to mask the error.

Testing must include both browsers and backends exchanging codes/tokens. A browser trusting a CA does not guarantee every backend trusts that CA.

## 6. Preparation Before Tightening HTTPS Requirements

A change to `sslRequired` can break login if HTTPS is not ready. Check in order:

1. The public hostname is defined and DNS resolves from all required callers.
2. The HTTPS endpoint serves a certificate with matching name, valid dates, and proper trust chain.
3. Reverse proxies and trusted sources are configured properly.
4. Metadata and redirects generated by Keycloak match the public URL.
5. Application clients have environment-appropriate HTTPS callbacks.
6. Backends and authorized admin tools can connect over a secure path.
7. A recovery procedure per operational process is ready if a change goes wrong.

The recovery plan must not be exposing an unprotected admin port to all sources. Maintain a controlled administrative path, least privilege, and clear procedures.

Check the selected realm. Modifying `learning` is not modifying `master`; conversely, losing the login path to the admin realm can impact the ability to fix other realms via the UI.

## 7. Realm Page Protection Headers

Many header settings reside under Security Defenses or an equivalent realm section. Headers help browsers handle documents more safely, but they do not replace authentication or authorization.

| Header/Group | Purpose | Points to Evaluate |
|---|---|---|
| `Content-Security-Policy` | Restricts content sources and behavior via directives | Must fit actual login pages, themes, and integrations |
| `X-Frame-Options` or CSP `frame-ancestors` | Reduces unauthorized framing and clickjacking | Verify flows with supported iframes |
| `X-Content-Type-Options` | Reduces incorrect MIME sniffing | Requires accurate MIME types for assets |
| `Strict-Transport-Security` | Instructs browsers to prefer HTTPS for the hostname per policy | Host-scoped; control max-age and scope |
| `Referrer-Policy` | Limits referrer information sent onward | Assess URLs and pages that may contain sensitive data |

Do not copy a header string from another system without testing. An overly broad policy may fail to protect as intended; an incompatible policy can break login pages.

### 7.1. CSP Must Be Compatible with Actual Content

A theme or authentication page may use scripts, styles, and assets through specific mechanisms. Setting `script-src 'self'` without understanding nonces/hashes and how pages are rendered can prevent legitimate code from running.

Start from the distribution's supported configuration, identify genuinely needed sources, and test each flow. When adding external resources, evaluate both dependencies and privileges browsers grant to that origin.

Do not open `*`, allow arbitrary scripts, or remove the entire policy just to make one asset load. Inspect specific errors in Console and Network, then adjust for verified needs.

### 7.2. Anti-Framing and Iframe Flows

Password entry pages must be protected against clickjacking. An integration checking SSO in an iframe may use different endpoints and conditions than regular login pages.

Do not allow every website to embed all Keycloak pages because one iframe flow failed. Identify exact endpoints, origins, and mechanisms supported by client/Keycloak, while accounting for browser cookie restrictions.

### 7.3. HSTS Is Host-Scoped, Not Realm-Path-Scoped

Suppose two realms are published under:

```text
https://sso.example.vn/realms/a
https://sso.example.vn/realms/b
```

HSTS is stored by browsers per hostname, not solely per `/realms/a` path. Therefore, an HSTS setting cannot be treated as completely independent for realm A alone when realms share a host.

`includeSubDomains`, if used, extends impact to subdomains per HSTS rules. Long max-ages and preload mechanisms must be evaluated at the domain governance level, not tested casually in one realm and assumed to be local.

HSTS only applies when browsers receive the policy over HTTPS under relevant rules. It does not fix bad certificates, protect non-browser backends, or replace TLS design.

### 7.4. Define Header Ownership

Proxies can also add or modify security headers. If both Keycloak and the proxy set different values, results can be confusing and some headers combine in specific ways.

Define where each header is owned, then inspect the final response received by the browser. Do not read only Admin Console settings and assume those are the sole values on the wire.

## 8. Brute-Force Protection in a Realm

Brute-force protection handles sequences of failed logins according to configured policy. Depending on version, options may include temporary lockouts, increasing wait times, counter resets, or permanent lockouts.

Parameter groups to understand include:

- Thresholds to trigger a response after failures.
- Initial wait time and how wait times escalate.
- Maximum wait time cap.
- How rapid consecutive attempts are handled.
- Time or conditions to reset counters.
- Lockout scope and how administrators recover accounts.

Do not pick values just to make a quick demo screen pass. Policy must balance password-guessing defense against attackers intentionally locking out legitimate users.

### Brute-Force Protection Does Not Replace Other Layers

This feature does not cover every form of abuse. A system may still need ingress rate limiting, load controls, MFA, and detection of distributed patterns across multiple accounts/addresses.

Do not assume enabling one realm toggle limits all admin endpoints, email sending, or APIs in the same way. Understand the mechanism's actual scope and monitor other journeys.

### Testing on a Small Scale

Use a dedicated lab account, a documented policy, and the minimal number of attempts needed. Avoid testing repeated failures against admin accounts or realms with real users.

Upon failed login messages, end users do not necessarily need to know specifically whether "account does not exist" or "account is locked". Details sufficient for investigation should appear in events/logs with proper access controls, reducing account enumeration.

## 9. Login and Recovery Policies That Must Accompany It

Transport protection is insufficient if account provisioning or recovery workflows are weak. When reviewing a realm, examine interrelated settings:

| Group | Questions to Answer |
|---|---|
| Self-registration | Is public registration allowed; who controls data and initial permissions? |
| Email | Does email need verification, does SMTP work, and do links use the right hostname? |
| Forgot password | Who can initiate it, do messages leak accounts, and do tokens expire appropriately? |
| Password policy | Does it match the risks and credential sources in use? |
| MFA/strong credentials | Which flows require it; do enrollment and recovery maintain the same assurance? |
| Remember Me | What is the impact on shared devices and session lifespans? |
| IdP linking | What are the conditions for trusting email, account linking, and upstream MFA? |
| Sessions and tokens | Do idle/max lifetimes and token lifespans match journeys? |

Do not enable email password recovery without testing SMTP and link security. Nor treat enabling email verification as proof that all addresses supplied by external IdPs meet the same standard unless mapping/trust policies are defined.

Changes to roles, flows, or sessions may not rewrite already-issued tokens. When rapid revocation effect is needed, evaluate both app/API verification mechanisms and token policies.

## 10. Realm Settings Do Not Replace Client Security

A realm requiring HTTPS can still contain a misconfigured client. Check separately:

- Are allowed Redirect URIs specific and environment-accurate?
- Are Web Origins restricted to actual needs?
- Does the client use public or confidential mode according to its ability to keep secrets?
- Are enabled flows fit for purpose without leaving unused capabilities on?
- Are Authorization Code and PKCE implemented properly for the client?
- How are client secrets/keys stored and rotated?

CORS, redirect URIs, and realm Require SSL answer different questions. Opening `Web Origins` does not validate callbacks, and enabling HTTPS does not stop an overly broad callback from leaking login results.

At the API, continue checking issuer, audience, timestamps, and resource permissions. Security headers on Keycloak pages do not substitute for those checks.

## 11. Hands-On Exercise in a Lab Realm

### 11.1. Preparation

Use a dedicated realm, such as `security-lab`, and a test user account. Do not modify the primary admin realm just to observe errors.

Before switching to stricter HTTPS requirements, the environment must have a working lab HTTPS path:

```text
https://sso-lab.example.test
```

The name above is illustrative; learners need working name resolution and an appropriate certificate in their environment. If the lab currently only has HTTP on localhost, set up TLS/proxy first. Do not set `all` and expect that setting to create HTTPS by itself.

Record:

```text
Selected realm
Current sslRequired value
Public hostname
TLS termination component
Proxy/header mechanism in use
Security headers prior to changes
How to restore configuration for this lab
```

### 11.2. Applying and Verifying HTTPS

In the Admin Console, select the right realm and locate the Require SSL/HTTPS field. Apply the target lab value once preparatory conditions are met.

Run a valid login flow over HTTPS, such as opening the realm's Account Console. Observe the authorization request and return to the client.

Then check HTTP behavior per your lab topology:

- If a proxy redirects HTTP, record the proxy response and final URL.
- If HTTP is blocked at ingress, record that authentication operations cannot be reached.
- If testing realm policy on a controlled lab path, observe how authentication operations are handled when the context does not meet HTTPS.

Do not test only metadata or static assets and extrapolate to the entire login policy. Do not expose internal listeners externally to run tests against real systems.

### 11.3. Checking Browser Headers

Open DevTools, preserve logs across navigations, and inspect responses of actual login pages. Record the final security headers.

Check:

1. Do values match the agreed owner?
2. Are there duplicate or conflicting values added by the proxy?
3. Does the Console report CSP blocking required resources?
4. Do login, MFA, required actions, and logout still work?
5. Do callbacks and email links use the right hostname/scheme?

Never include cookies, passwords, authorization codes, or tokens in shared screenshots/logs.

### 11.4. Limited Brute-Force Testing

On a dedicated lab account, pick a known test policy and perform the minimum failed logins needed to observe the reaction. Inspect admin events, then confirm how the account behaves after the configured wait period or recovery action.

Do not use high attempt counts or automated request blasting. The goal is understanding policy and evidence, not stressing the system.

## 12. Diagnosing by Symptom

| Symptom | What to Check |
|---|---|
| Reports HTTPS required after realm change | Actual access path, whether TLS exists, scheme context behind proxy |
| Browser opens fine but backend fails TLS on code exchange | Trust store/CA, hostname, certificate chain, and backend clock |
| Redirect goes to HTTP or internal hostname | Public hostname and proxy/header configuration |
| HTTP still works on an unexpected path | Ingress/listener, exposed internal listener, and realm policy on exact operation |
| Blank login page or scripts fail to run | CSP, theme, MIME types, and headers modified by proxy |
| Iframe SSO fails | Supported endpoint/mechanism, frame policy, SameSite, and browser cookie limits |
| HSTS affects other realms on the same host | Host scope of HSTS and where headers are set |
| Legitimate user cannot log in after failures | Brute-force policy, counters, lock state, and auth events |
| Password recovery does not complete | SMTP, link hostname, expiration, and required actions |

Do not resolve errors by simultaneously lowering `sslRequired`, opening CORS, removing CSP, and weakening MFA. Identify the failing layer and fix the exact configuration, because each mechanism protects a different boundary.

## 13. Controlled Changes and Impact Scope

A realm security change should have an owner, rationale, and verification criteria. In multi-realm systems, distinguish realm-specific policies from parts shared at the proxy/hostname level.

For example:

| Change | Scope to Evaluate |
|---|---|
| `sslRequired` of one realm | Auth flows and integrations of that realm, related proxy context |
| Certificate on shared hostname | All realms and clients calling via that hostname |
| HSTS on shared hostname | Browsers accessing the hostname and potentially subdomains per policy |
| CSP/theme of one realm | Pages and flows using that configuration |
| Brute-force policy | Users and authentication activity within mechanism scope |
| Trusted proxy configuration | All requests passing through affected listeners/deployment paths |

Before changing, back up necessary configuration safely; never create an export containing secrets and share it like ordinary documentation. Afterward, verify login, MFA, callbacks, tokens, recovery, and administration within affected scope.

Rollback capability must be prepared at the right layer. Editing a realm will not undo a proxy certificate; changing a proxy header will not fix a misconfigured authentication flow. If an incident occurs, use the controlled admin path and log corrective changes.

## 14. Configuration Completion Criteria

A realm meets security goals when you can demonstrate:

- HTTPS path operates with accurate hostname and trust chain.
- Require SSL policy is appropriate, without relying on spoofed headers or wrong proxy assumptions.
- Published URLs, callbacks, and action links use intended addresses.
- Final security headers have clear owners and are compatible with legitimate flows.
- Brute-force protection, registration, recovery, and MFA match risk levels, with observability and operational procedures.
- Clients and APIs still perform checks within their responsibility.
- Changes can be verified and rolled back without opening an unprotected access path.

Require SSL is one piece of realm security architecture. Combined properly with TLS, proxies, browser headers, and account policies, it helps Keycloak maintain a trustworthy authentication boundary for applications sharing the identity platform.