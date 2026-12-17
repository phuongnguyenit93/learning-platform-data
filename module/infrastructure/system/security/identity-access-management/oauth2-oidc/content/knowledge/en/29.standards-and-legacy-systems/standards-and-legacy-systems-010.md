# Migrating Legacy Systems Without Expanding Privileges or Leaking Tokens

Many organizations already operate login systems, APIs, and integrations that run reliably before adopting OAuth 2.0 or OpenID Connect (OIDC). Legacy systems may use custom session cookies, API keys, HTTP Basic, homegrown tokens, SAML, or internal role-based authorization. When migrating to OAuth/OIDC, major risks often emerge at the bridge between the two models: legacy permissions are mapped too broadly, tokens are forwarded to the wrong APIs, credentials appear in logs, or legacy mechanisms remain accepted indefinitely.

The goal of migration is to move authentication and authorization onto a model with an explicit contract while keeping approved permissions unchanged or narrower. Turning an API key into an access token must not be treated as automatically safer; the new token must have an issuer, audience, scope, lifetime, and subject aligned with its purpose. During transition, you need visibility into which requests use the new mechanism, which still depend on the legacy system, and how each credential can be revoked.

In the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, this lesson focuses on a migration path for legacy systems that neither expands privileges nor leaks tokens. The scope covers inventory, identity/permission mapping, gateways and adapters, token exchange where appropriate, controlled dual-run, testing, rollback, and retiring legacy mechanisms. The principles apply to web, mobile, APIs, service-to-service calls, and integrated systems; they do not depend on Java, Spring, or Spring Security.

## Why Does Legacy Migration Easily Introduce New Risks?

A legacy system may have accumulated many implicit rules:

- A single API key shared across multiple applications or environments.
- A session cookie representing both user identity and access to multiple systems.
- An internal token with no audience or scope restrictions.
- A gateway authenticating requests while backend APIs blindly trust every header forwarded by the gateway.
- Internal roles like `ADMIN` mapped directly to a very broad scope.
- Background jobs using an administrator account's credentials instead of a dedicated workload identity.
- Tokens or API keys stored in config files, URLs, logs, deployment scripts, or source repositories.

Adding an authorization server can amplify legacy problems. For instance, if a shared API key grants read and write access across the entire system, converting that key into an access token with an `admin` scope does not achieve least privilege. If a gateway exchanges a session cookie for an access token without accurately identifying the user and target resource, the new token may grant broader permissions than the original session.

A safe migration must answer four questions:

1. Which user or workload is calling the API?
2. Which actions is the request allowed to perform, on which resources?
3. Which API was the token issued for, and where is it validated?
4. When a credential is compromised or permissions change, can it be revoked and its validity checked across all components?

## Build an Inventory Before Making Changes

Do not start by minting tokens for every system. First, inventory existing clients, APIs, credentials, authentication flows, and authorization rules.

| Category | What to collect | Risks to look for |
|---|---|---|
| Clients/applications | Owner, app type, environment, redirects/callbacks, API call flows | Unowned clients, shared secrets, uncontrolled redirects |
| APIs/resource servers | Resource identifier, endpoints, data, actions, callers | APIs not verifying callers, shared audiences, overly broad permissions |
| Credentials | API keys, passwords, session cookies, custom tokens, certificates | Hardcoded credentials, no expiration, impossible to revoke individually |
| Identities | User IDs, service accounts, tenants, groups, and identity sources | Duplicate IDs, wrong tenant mapping, shared accounts |
| Permissions | Roles, permissions, ACLs, object-level policies | Overly broad roles, unclear inherited permissions, unowned legacy privileges |
| Tokens/sessions | Storage, transport, TTL, refresh, logout, caching | Tokens in logs/URLs, non-expiring sessions, caches retaining stale rights |
| Integrations | Gateways, message brokers, batch jobs, webhooks, partner systems | Tokens forwarded to wrong audiences, spoofed headers, secrets in payloads |
| Operations | Logging, auditing, rotation, incident response, rollback | Unable to tell which credentials are impacted, unable to disable legacy paths |

Every credential needs an owner, purpose, permissions, usage boundary, storage location, lifetime, rotation process, and revocation mechanism. If an owner or purpose cannot be identified, do not automatically migrate that credential to the new model; isolate and investigate it first.

## Define the Target Model by Caller Type

Not every component needs the same OAuth flow. Select the client type based on how the component operates:

| Caller | Typical target model | What to protect |
|---|---|---|
| Web app with backend/BFF | Authorization Code Flow; backend holds tokens | Session cookies, CSRF, client authentication, server-side refresh tokens |
| SPA | Public client with Authorization Code + PKCE | No client secret, token exposure, XSS, refresh rotation or sender constraints |
| Mobile/native app | Public client with Authorization Code + PKCE via system browser | Redirect URIs, deep links, secure storage, device locking, and token lifecycle |
| Service-to-service | Client Credentials or appropriate workload identity | Dedicated workload identity, private keys/certificates, narrow scopes and audiences |
| Batch job/scheduler | Workload identity or confidential client | Credentials decoupled from user accounts, permissions scoped strictly to the job |
| External partner | Dedicated client registration and partner-appropriate flow | Tenant/client isolation, consent, redirects, and independent revocation |

Do not turn a shared service account into a single client representing all applications. Each workload or partner should have its own identity and credentials so permissions can be bounded, audited, and revoked independently.

## Mapping Legacy Permissions to New Scopes and Policies

Permission mapping is where privilege escalation most easily happens. Legacy roles are often business labels, whereas scopes describe permissions granted to a client against an API/resource. The two concepts are not equivalent.

For example, a legacy system has roles:

~~~text
CUSTOMER_VIEWER
CUSTOMER_SUPPORT
CUSTOMER_ADMIN
~~~

Do not map them directly to:

~~~text
scope=customers.admin
~~~

for everyone holding the `CUSTOMER_SUPPORT` role. Instead, decompose permissions by action and resource:

| Legacy privilege | Actual actions | Possible scope/API permission |
|---|---|---|
| `CUSTOMER_VIEWER` | Read customer profiles within permitted scope | `customers.read` |
| `CUSTOMER_SUPPORT` | Read profiles and update specific support fields | `customers.read`, `customers.support.update` |
| `CUSTOMER_ADMIN` | Administer users within assigned tenant | `customers.admin` scoped to constrained resource/tenant |

These are illustrative examples. Verify actual legacy permissions before mapping. If a legacy role allowed cross-tenant access, do not preserve that privilege by default in new tokens. Enforce tenant boundaries, resource ownership, business rules, and object-level permissions at the resource server.

### Distinguishing scope, role, and policy

- **Scope** describes the permissions granted to a client to call a resource/API within a grant.
- **Role** typically describes a group of responsibilities for a user or workload in a business domain.
- **Permission/policy** determines whether a specific action is allowed on a specific resource in the current context.

The resource server can evaluate scope as an entry check and then verify subject, tenant, ownership, resource state, and business policy. Do not embed huge ACLs in access tokens if data changes frequently or tokens live for a while; claims inside a token are a snapshot at issuance time.

### Principles to avoid expanding privileges

1. Start with the smallest privileges required for each API and client.
2. Separate read, create, update, delete, and administrative permissions.
3. Restrict audience per resource server; never use a single catch-all audience across all APIs.
4. Enforce tenant isolation and resource ownership server-side.
5. Do not grant higher privileges merely because a legacy request previously passed through a gateway.
6. Do not convert ambiguous roles into broad scopes.
7. Unknown permissions must be denied or routed to a review workflow.
8. Log denied requests during shadow phases to uncover missing mappings instead of broadening permissions to make failing requests pass.

## Designing Adapters or Gateways During Transition

Legacy systems may not yet support OAuth/OIDC. An adapter or gateway can enable incremental migration, but it represents a sensitive trust boundary.

Illustrative flow:

~~~mermaid
flowchart LR
    C[Modern client] -->|Access token| G[API gateway / adapter]
    G --> V[Verify issuer, audience, scope]
    V --> P[Policy by subject, tenant, resource]
    P -->|Allowed request| A[Legacy adapter]
    A --> L[Legacy API]
    L --> A
    A --> G
    G --> C
~~~

The gateway must verify the token before forwarding requests. The adapter forwards only the minimal identity and permissions required by the legacy system over a protected internal channel. Do not forward raw bearer tokens to a legacy API if that API is not registered as an audience and has no proper token validation mechanism.

If the legacy system expects headers such as `X-User` or `X-Role`, the gateway must strip any caller-supplied headers of the same name and populate verified values itself. The channel from gateway to adapter requires service-to-service authentication, network restriction, and header-spoofing protection. If the legacy API can be reached directly from networks outside the gateway, an attacker can bypass the new verification layer.

The adapter must never escalate privileges. For example, if an access token holds `customers.read`, the adapter must not translate the request using a legacy admin account simply because the legacy system only supports one administrative credential. If the legacy system cannot express narrow permissions, add enforcement at the adapter, split credentials, or restrict endpoints before allowing migration.

## Handling Legacy Credentials

### Shared API keys

Legacy API keys often lack a clear subject, audience, scope, or expiration. Create dedicated client identities for each consumer, grant permissions per API/resource, and set lifetimes. Do not turn a shared API key into a shared refresh token.

If an API key must be maintained temporarily:

- Store hashes or values in a secret manager; never commit to source control.
- Bind the key to a single consumer and a specific set of endpoints.
- Set an expiration date, quota, and replacement plan.
- Support two overlapping keys during controlled rotation if needed.
- Audit by key ID, never log the secret.
- Ensure individual keys can be revoked without affecting other consumers.

### Legacy session cookies

A session cookie represents an application session, not an OAuth access token. If a session must be exchanged for tokens, the backend must verify a valid session, subject, client, audience, and allowed permissions. Do not copy a legacy session cookie into an `Authorization` header or send cookies to other resource servers.

A BFF can maintain the legacy session server-side while calling new APIs with access tokens issued to the backend. Protect session cookies, defend against CSRF, rotate session IDs after login, and destroy server-side sessions on logout.

### HTTP Basic or passwords in integrations

HTTP Basic and raw passwords used between services create hard-to-manage, easily reused credentials. Migrate to workload identities or appropriate client authentication. Do not put legacy passwords into custom claims or access tokens. If a temporary bridge is needed, the adapter keeps legacy credentials in a secret manager and allows only a defined set of requests; legacy credentials must have short lifetimes and a retirement plan.

### Homegrown or legacy tokens

Do not accept a JWT simply because it parses. Legacy tokens may use different algorithms, issuers, claims, or key management. Resource servers must clearly separate issuers and token profiles; never let a single endpoint accept both new and old tokens in an unconstrained "try one after another" mode.

If dual support is required, define separate trust configurations per token type with distinct issuers, audiences, algorithms, keys, and lifetimes. Set a retirement date and track metrics per token type.

## Token Exchange and Bridging Two Domains

OAuth 2.0 Token Exchange (RFC 8693) can be used when a service needs to exchange an existing security token for a new token targeted at a different resource or actor. This can support intermediary gateway/service architectures, but only when supported by the authorization server and built on explicit trust relationships.

For example, a backend receives an access token intended for the API gateway and needs a new token scoped specifically for the Orders API. Rather than forwarding the old token to an API outside its audience, the backend can request a policy-governed token exchange:

~~~text
subject_token = current access token
subject_token_type = access token type
requested_token_type = access token type
audience = Orders API
scope = orders.read
~~~

The authorization server must verify the subject token, the client performing the exchange, the actor if present, the target resource/audience, and delegable permissions. The new token is issued only within policy bounds.

Token exchange is not a tool to turn untrusted credentials into trusted tokens. Do not exchange an arbitrary API key or session ID without well-defined origin, subject, and permission verification. Do not use exchange to expand scopes or audiences beyond the original grant. Prevent confused deputy attacks: an intermediary service must never use its own broad privileges to execute requests exceeding the caller's permissions.

## Never Forward Tokens to the Wrong Audience

Access tokens are issued for a specific resource server or set of resources. If a token's audience is `Legacy Gateway`, do not automatically forward it to `Billing API` or `Customer API`.

Principles:

- Each resource server validates its own audience.
- The gateway forwards a token only when the target API is a valid audience and the token profile permits it.
- If a different token is needed for the target API, use token exchange or a supported issuance flow.
- Never use a single global access token across all microservices.
- Never send access tokens to legacy systems via arbitrary headers if those systems cannot validate tokens.
- Never pass tokens through message queues or webhook payloads without a clear credential propagation model.

A service may receive a caller's token and then call another API using its own token. Decide explicitly whether the downstream API should see the caller's identity, the workload's identity, or both; use actor/subject claims per contract and restrict permissions. Never silently replace the caller with a service admin.

## Preventing Token Leakage During Migration

Migration often adds logs, proxies, adapters, and scripts. Every new component is a potential token leak vector.

| Location | How tokens can leak | Mitigation |
|---|---|---|
| URL/query string | Tokens saved in browser history, proxy logs, referrers, or analytics | Pass bearer tokens only in the `Authorization` header or profile-specified mechanism |
| Access log/reverse proxy | `Authorization` header logged verbatim | Redact `Authorization`, cookies, tokens, and client assertions |
| Application logs | Request/response debugging or exceptions printing all headers | Use log field allowlists, mask credentials, and review log formats |
| Traces/APM | Headers or bodies captured automatically | Disable token capture, apply attribute filtering, and restrict trace access |
| Message queues | Tokens embedded in event payloads and retained long-term | Avoid sending tokens; use workload identity or controlled credential propagation |
| Config files/CI | Secrets committed in repositories, artifacts, or build logs | Use secret managers, short-lived credentials, and secret scanning |
| Support dumps/crash reports | Memory or headers included in dumps | Limit sensitive dumps, scrub data, and enforce retention |
| Browser storage | XSS reads tokens in `localStorage`/`IndexedDB` | Prefer BFF where suitable; shorten token lifetimes and prevent XSS |

Never use an access token as a correlation ID. To trace requests, generate a dedicated random request ID and log that ID instead. Never log raw tokens for debugging convenience.

## Phased Migration Strategy

### Phase 1: Discovery and classification

Collect inventory, identify owners, and map callers/APIs/credentials/permissions. Classify data and operations by sensitivity. Identify which systems can migrate directly, which need adapters, and which must remain temporarily unchanged due to partner dependencies.

### Phase 2: Define the target model

Select the authorization server, issuer, client types, redirect URIs, resource identifiers, token profiles, scopes, audiences, TTLs, refresh policies, and revocation mechanisms. Define mapping policies from legacy roles/ACLs to new permissions. Explicitly list privileges that must not be carried over.

### Phase 3: Build foundation and isolated testing

Register dedicated clients, configure keys and secret management, deploy validators at resource servers, and set up adapters/gateways and auditing as needed. Test valid tokens, wrong issuers/audiences, missing scopes, expired tokens, revoked tokens, and direct requests bypassing the gateway.

### Phase 4: Constrained dual-run

Start with a low-risk consumer or API cohort. Permit legacy mechanisms only for approved clients. Measure new vs. legacy request ratios, denied permissions, token validation errors, and adapter errors. Never enable fallback from OAuth to legacy credentials on arbitrary errors; broad fallback creates a downgrade path.

### Phase 5: Gradual cutover and narrowing legacy privileges

Migrate consumers/APIs incrementally, tightening legacy scopes and credentials in waves. After each wave, verify successful traffic, effective permissions, audit logs, and rollback readiness. Eliminate shared credentials before expanding to sensitive systems.

### Phase 6: Decommission legacy mechanisms

Set cutoff dates, notify consumers, revoke old API keys/passwords/tokens, shut down legacy endpoints, and remove unnecessary adapters. Monitor requests hitting disabled credentials to catch overlooked consumers. Never leave legacy authentication active as a permanent fallback access path.

~~~mermaid
flowchart TD
    A[Inventory clients, APIs, credentials, permissions] --> B[Threat model and risk classification]
    B --> C[Design issuer, clients, audiences, scopes]
    C --> D[Deploy validators and adapters]
    D --> E[Run negative tests]
    E --> F[Constrained dual-run]
    F --> G{Metrics and policies met?}
    G -- No --> H[Adjust mapping or roll back wave]
    H --> F
    G -- Yes --> I[Migrate next consumer]
    I --> J[Narrow legacy credentials]
    J --> K[Revoke and disable legacy path]
    K --> L[Post-migration monitoring]
~~~

## Dual-Run Without Creating a Downgrade Path

During dual-run, the system may receive requests using both old and new mechanisms. Clearly distinguish:

- Which clients are allowed to use legacy credentials.
- Which endpoints still accept legacy mechanisms.
- Which credentials remain active and their expiration dates.
- Which policy applies to each request type.
- How invalid new tokens are handled.

Do not implement logic like "if the OAuth token fails, try the legacy API key." An attacker can intentionally trigger token validation failures to force the system onto the legacy path. If compatibility fallback is required, determine allowed callers/endpoints up front before accepting the request, using dedicated credentials and separate auditing; never fall back based on token validation errors.

An invalid request under the new mechanism must be rejected. Migrated clients must not be allowed to revert to legacy mechanisms simply because a token expired, lacked a scope, or failed issuer validation. Resolve those errors by issuing valid tokens, fixing policies, or requesting appropriate permissions.

## Testing Permissions and Tokens Before Cutover

Tests must verify both permitted and denied behaviors:

| Case | Expected outcome |
|---|---|
| Token with valid issuer, audience, expiration, and scope | Only actions permitted by policy succeed |
| Token with valid scope but subject belongs to another tenant | Denied per tenant/object policy |
| Token meant for API A sent to API B | Rejected due to audience mismatch |
| Expired or revoked token | Rejected per designed state/TTL mechanism |
| Token missing required scope | Rejected with `403` per API contract |
| Token with invalid signature/issuer | Rejected with `401` |
| Expired legacy API key | Rejected; never falls back to other permissions |
| Caller spoofing `X-User`/`X-Role` headers | Gateway strips incoming headers and forwards only verified identity |
| Request calling backend API directly, bypassing gateway | API still enforces validation or network blocks direct access |
| Invalid OAuth token accompanied by legacy key | No fallback unless caller is in an approved dual-run cohort |
| Token logged in logs/traces | Tests prove credentials are redacted |
| Revoking one client's credentials | Other clients remain unaffected because each has its own identity |

Use test accounts and synthetic data. Never put production tokens or real personal data in test suites, fixtures, screenshots, or bug reports.

## Rollback Without Expanding Privileges

Rollback means returning a migration wave to a previously stable state. It does not mean restoring all old credentials or reopening shared admin privileges.

Before cutover, define:

- Which adapter/gateway version can be rolled back to.
- Which clients are permitted to temporarily revert to legacy mode.
- Which legacy credentials remain valid and what permissions they hold.
- Rollback trigger conditions and approvers.
- Maximum duration for a rollback and subsequent revocation steps.
- How tokens issued during the migration wave will be handled.

If rollback requires re-enabling legacy credentials, enable them only for the approved clients, endpoints, and time window. Never reuse secrets suspected of compromise. If a credential incident occurs, issue new least-privilege credentials and revoke old ones.

Never roll back by disabling all token validation or accepting any issuer/audience. When the new system fails, fail closed for sensitive operations and provide a controlled recovery process.

## Example: Migrating a Customer Management API

A legacy CRM system uses one API key shared across three applications: a portal, a support tool, and a batch export. The API key allows read/write access across all customers. The new system requires OAuth/OIDC:

1. Inventory identifies the three consumers, along with the exact endpoints and actions each consumer needs.
2. Three separate clients are registered. The portal uses Authorization Code + PKCE or BFF; the support tool uses an appropriate web flow; the batch export uses workload identity/client credentials.
3. A resource audience is created for the Customer API alongside distinct scopes such as `customers.read`, `customers.support.update`, and `customers.export`.
4. The resource server enforces scopes, subject, tenant, and per-customer permissions.
5. The legacy adapter forwards only policy-authorized requests. It never uses a shared admin API key to bypass caller permissions.
6. Dual-run proceeds with a pilot user/client cohort; logs record only client ID, scope, audience, and request ID—never tokens.
7. Once metrics stabilize, each consumer migrates and the shared key is revoked.
8. Post-cutover, legacy endpoints are closed or network-restricted to the adapter during cleanup; any remaining requests using the old key are monitored.

As a result, each consumer has its own identity and permissions. If the batch export is compromised, its credentials can be revoked without taking down the portal or support tool.

## Common Mistakes

- Converting a shared API key into an `admin`-scoped access token without decomposing permissions.
- Mapping legacy roles one-to-one into broad scopes.
- Using one shared audience across multiple APIs.
- Forwarding bearer tokens to legacy APIs that cannot validate tokens.
- Letting APIs behind a gateway trust caller-supplied `X-User`/`X-Role` headers.
- Using a legacy admin account for every adapter or workload.
- Automatically falling back to API keys when OAuth validation fails.
- Leaving legacy mechanisms running indefinitely after cutover.
- Writing tokens into URLs, access logs, traces, analytics, or message payloads.
- Running dual-run without tracking requests per client/credential.
- Revoking a shared API key without knowing which consumers depend on it.
- Rolling back by disabling token validation or widening permissions.
- Using token exchange to escalate privileges beyond the original subject's permissions.
- Testing only the happy path while skipping tenant isolation, audience, scope, and revocation checks.

## Migration Checklist

- [ ] Inventory clients, APIs, credentials, owners, permissions, and storage locations.
- [ ] Classify data, actions, and risk levels for every API.
- [ ] Select OAuth/OIDC flows matched to browsers, native apps, workloads, and partners.
- [ ] Register separate clients; never use shared client secrets in public clients.
- [ ] Define issuer, audience/resource, scopes, TTLs, refresh, and revocation policies.
- [ ] Map legacy privileges by action/resource/tenant; never map broad roles one-to-one into admin scopes.
- [ ] Keep business authorization and ownership checks at the resource server.
- [ ] Operate gateways/adapters as protected trust boundaries; strip caller-supplied identity headers.
- [ ] Never forward tokens to the wrong audience; use token exchange only when supported by policy and provider.
- [ ] Redact tokens from logs, traces, URLs, analytics, backups, and message payloads.
- [ ] Run dual-run against an approved client/endpoint list without falling back on validation errors.
- [ ] Test negative cases, revocation, tenant isolation, and direct backend access.
- [ ] Establish clear cutover/rollback metrics and thresholds.
- [ ] Revoke old credentials and close legacy access paths on schedule.
- [ ] Maintain auditing, ownership, and incident response procedures for every new client/credential.

## Self-Check Questions

1. Why must credentials and permissions be inventoried before issuing new tokens?
2. How do scopes, roles, and policies differ when mapping from a legacy system?
3. Why should access tokens never be forwarded to an API with a different audience?
4. What must an adapter/gateway do to prevent callers from spoofing identity headers?
5. When can OAuth 2.0 Token Exchange (RFC 8693) assist migration, and what are its limits?
6. Why does falling back from OAuth to an API key on token validation failure create a downgrade path?
7. How can dual-run operate without unintentionally granting broader permissions?
8. During rollback, why must token validation never be disabled and potentially compromised shared secrets never be restored?
9. Which test cases are required before revoking legacy credentials?
10. Why should each client/workload have its own credentials for independent revocation?

Learners have mastered this lesson when they can inventory a legacy system, design least-privilege mappings, position adapters/token exchange appropriately, run constrained dual-run, and complete cutover/rollback without creating weaker access paths or leaking tokens.
