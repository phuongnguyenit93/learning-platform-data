# Environment-Specific Configuration Binding

An OAuth 2.0/OpenID Connect system typically runs across multiple environments such as local development, shared development, test, staging, and production. Each environment has its own authorization server, client registration, redirect URIs, resource servers, signing keys, secrets, cookies, and data. If configurations are mixed, an application may send users to the wrong login server, accept tokens issued for another environment, write production credentials into test logs, or route real data into test systems.

Each environment must be treated as a distinct trust boundary. Client IDs, issuers, audiences, callbacks, JWKS trust, credentials, and policies must be bound to the selected environment. Environment selection must come from trusted deployment configuration, never from query parameters, headers, or user-controlled inputs.

Within module SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC, this lesson explains how to bind OAuth/OIDC configuration per environment, manage configs and secrets, prevent cross-environment tokens, validate configurations prior to promotion, and operate changes safely. The content applies to web, mobile, APIs, and service-to-service workloads, independent of Java, Spring, or Spring Security.

## Why separate configuration by environment?

Environments serve different purposes:

- **Local development:** runs on an individual machine, often using loopback callbacks or simulated environments.
- **Development:** early integration, synthetic/test data, and frequent changes.
- **Test/QA:** functional, security, and compatibility verification using synthetic datasets.
- **Staging/pre-production:** mirrors production configuration to validate releases.
- **Production:** serves real users, real data, and live transactions.

Sharing credentials or trust across environments lets compromises in weakly controlled environments impact production. For example:

- Tokens issued by a development issuer are accepted by a production API because the validator trusts an overly broad JWKS or issuer.
- A staging callback is registered on the production client, creating unnecessary redirect paths.
- Production secrets are copied into test CI, logs, or developer machines.
- Shared client IDs prevent audits from distinguishing staging requests from production requests.
- Resource servers accept a generic audience, allowing test tokens to call live APIs.
- Default configuration silently falls back to production endpoints when an environment variable is missing.

Separating environments limits blast radius, simplifies credential revocation, and makes audits show clearly where each request originated.

## Each environment is a trust boundary

A complete OAuth/OIDC configuration is not just an authorization server URL. It comprises interconnected components that must be validated as a cohesive set:

| Component | Environment-specific binding |
|---|---|
| Issuer/OP | Dedicated issuer or separate trust configuration, pinned per environment |
| Discovery metadata | Fetched only from the configured issuer; verify metadata `issuer` matches strictly |
| Client registration | Separate client ID; client authentication and redirect URIs per environment |
| Redirect/callback URIs | Exact list, no wildcards; dev callbacks must never work in production |
| Post-logout redirect URIs | Registered separately and checked strictly |
| Resource/audience | Audience dedicated to that environment's API |
| Scope/authorization policy | Permissions scoped strictly to the environment and needed functions |
| Signing keys/JWKS | Signing keys and trust stores not arbitrarily shared across environments |
| Client secret/private key | Dedicated secrets stored in the appropriate secret manager or KMS |
| Cookie/session | Separate domain, `Secure`, `SameSite`, cookie name, and session store |
| CORS/origins | Exact origin allowlist per environment; no wildcard with credentials |
| API endpoints | Base URLs and network routes for the exact environment |
| Logging/monitoring | No mixing of sensitive data; separate access controls and retention |
| Data stores | Separate accounts, databases, buckets, queues, and test datasets |

Every environment must define each component explicitly. Never let a missing value silently fall back to another environment's setting.

## Reference configuration matrix

The example below illustrates environment separation. URLs and identifiers are illustrative placeholders:

| Setting | Development | Test | Staging | Production |
|---|---|---|---|---|
| Issuer | `https://id.dev.example.test/` | `https://id.test.example.test/` | `https://id.staging.example.test/` | `https://id.example.com/` |
| Client ID | `portal-dev` | `portal-test` | `portal-staging` | `portal-prod` |
| Callback | `https://portal.dev.example.test/oidc/callback` | `https://portal.test.example.test/oidc/callback` | `https://portal.staging.example.test/oidc/callback` | `https://portal.example.com/oidc/callback` |
| API audience | `https://api.dev.example.test/` | `https://api.test.example.test/` | `https://api.staging.example.test/` | `https://api.example.com/` |
| Cookie domain | `portal.dev.example.test` | `portal.test.example.test` | `portal.staging.example.test` | `portal.example.com` |
| Signing key | Dev key set | Test key set | Staging key set | Production key set |
| Client credential | Dev secret/key | Test secret/key | Staging secret/key | Production secret/key |
| Data | Synthetic | Test fixtures | Synthetic/masked | Production data |

Not every organization needs four physically separate issuers if the provider supports isolated tenants or realms. However, trust configurations, client registrations, keys, audiences, and policies must be sufficiently isolated so tokens from one environment cannot be used in another. If one issuer serves multiple environments, enforce explicit partitioning by issuer/tenant/client and validate strictly; never rely on display names.

## Binding issuer and discovery metadata

Issuer is the identifier of the authorization server/OpenID Provider. The client must know the trusted issuer ahead of time for the running environment. Never read arbitrary issuers from user-submitted URLs, request parameters, tenant headers, or callbacks.

When using discovery:

1. Select the issuer from approved deployment configuration.
2. Construct the discovery URL per OIDC Discovery or OAuth Authorization Server Metadata rules.
3. Fetch metadata over TLS and verify the `issuer` field matches the configured issuer strictly.
4. Use only the authorization endpoint, token endpoint, JWKS URI, and other endpoints from verified metadata.
5. Cache metadata per issuer; never share caches across different issuers.
6. Apply controlled trust update procedures when metadata changes.

Never auto-discover issuers from email domains or query parameters without an allowlist and verification workflow. If an application supports multiple tenants/IdPs, the tenant-to-issuer mapping must come from trusted administrative configuration.

Staging and production issuers must be distinguished in validators. Tokens carrying a staging `iss` must be rejected in production even if signed with a key trusted by another system.

## Client registration and redirect URIs

Each environment should have its own client registration. This supports auditing, callback restriction, independent credential rotation, and isolated revocation.

Principles:

- Use distinct client IDs for dev, test, staging, and production.
- Register full, exact redirect URIs; avoid wildcards or overly broad patterns.
- Do not register `localhost`, loopback IP callbacks, or test custom schemes in production clients unless an evaluated native-app requirement exists.
- Separate `post_logout_redirect_uri` per environment.
- Never allow arbitrary redirect URIs from query parameters.
- Public clients such as SPAs/native apps hold no client secret; use Authorization Code Flow with PKCE.
- Confidential clients use appropriate client authentication and environment-specific credentials.
- When changing domains or callbacks, update registrations and test before release.

Callback examples:

~~~text
Development: https://portal.dev.example.test/oidc/callback
Staging:     https://portal.staging.example.test/oidc/callback
Production:  https://portal.example.com/oidc/callback
~~~

A staging callback should never be accepted to receive authorization responses for production. Redirect URIs must be matched strictly against client registration, not merely by hostname or suffix.

## Audience, resource, and scope by environment

Access tokens are issued for specific resource servers or resources. Production APIs must accept only tokens with production-appropriate issuer and audience.

Example:

~~~text
Development API audience:
  https://api.dev.example.test/

Production API audience:
  https://api.example.com/
~~~

Avoid generic audiences like `api` across all environments if doing so prevents resource servers from distinguishing tokens. Resource servers must verify:

- Issuer belongs to production trust configuration.
- Audience includes the exact identifier of the production API.
- Token lifetime, signature, or status is valid.
- Scopes/permissions match the endpoint.
- Sender constraint if the token is key-bound.
- Tenant/resource ownership and business policies.

Scope names may look identical across environments, yet effective permissions must be configured independently. For example, `payments.create` in staging affects only synthetic data; it must never map to creating live production payments.

Never use a staging access token to call a production API simply because both APIs share endpoint paths or schemas.

## Separating signing keys, JWKS, and trust stores

Token signing keys are critical security assets. Never share a private key between development and production when separation is feasible.

Principles:

- Each issuer or environment maintains its own key set and management procedures.
- Production private keys reside in HSM/KMS or appropriate secure boundaries; restrict which humans and workloads can sign.
- Never copy production private keys onto personal machines, test CI, or staging.
- Public JWKS may be published, yet resource servers must fetch from the JWKS URI of the trusted issuer.
- Never merge multiple JWKS into one shared key store and verify tokens without checking issuer.
- Resolve `kid` within the corresponding issuer's JWKS; never search `kid` across environments.
- Rotate keys on schedule with overlap windows and emergency revocation capability.
- Audit key management actions without logging private keys or tokens.

If staging and production accidentally share a key, a token signed in staging could pass signature verification in production if validators omit issuer/audience checks. Key separation lowers risk, though it never replaces checking issuer, audience, and token profile.

## Managing client secrets and private keys

Credentials must be separated by client and environment:

- Store confidential client secrets in a secret manager; never store them in source control or public config files.
- Use `private_key_jwt` or mTLS when supported by the profile; use dedicated private keys per client and environment.
- Never embed client secrets in SPAs or mobile binaries.
- Never use production secrets in test pipelines, fixtures, local environments, or screenshots.
- Grant secret read access by workload identity under least privilege.
- Support rotation, versioning, and revocation; never hard-code secrets in shared images or artifacts.
- Redact credentials in logs, traces, crash reports, and error messages.

Public clients cannot keep shared secrets. For SPAs and native apps, the client ID is not a secret; protect the flow using PKCE, redirect URIs, token lifecycles, and sender constraints where appropriate.

Example secret reference structure:

~~~text
OIDC_CLIENT_SECRET_REF=secret://identity/portal/staging/client-secret
OIDC_SIGNING_KEY_REF=kms://identity/portal/staging/signing-key
~~~

These are illustrative reference identifiers. Real secret values are loaded at runtime only by authorized workloads; never commit secret values into repositories.

## Cookies, sessions, and CORS per environment

Cookies and sessions must also be isolated per host and environment:

- Use distinct hosts for dev, staging, and production whenever possible.
- Never set overly broad `Domain` attributes that send production cookies to test subdomains.
- Production session cookies must set `Secure` and `HttpOnly`; select `SameSite` per login flow and CSRF needs.
- Use distinct cookie names if environments can coexist under the same browser profile.
- Use separate session stores; never share a session database between staging and production.
- Invalidate stale sessions when issuer/client configuration changes or credentials suffer incidents.

CORS allowlists must enumerate exact origins for each environment. Never combine `Access-Control-Allow-Origin: *` with credentialed requests. Never reflect arbitrary `Origin` headers from requests. CORS does not replace CSRF protections or authorization.

When using cookies for sessions, enforce CSRF tokens, `Origin`/`Referer` checks, and `SameSite` per threat model. A staging origin must never be permitted to send credentials to a production API simply because both environments share a parent domain.

## Native/mobile configuration per environment

Native applications add constraints around bundle identifiers, application IDs, signing certificates, and redirect URIs:

- Separate app identifiers or registrations per environment as required by platform and release processes.
- Register exact redirect URIs matching the app/environment.
- Use domain-verified Universal Links/App Links or carefully designed custom schemes; never let two separate apps intercept callbacks uncontrollably.
- Keep client secrets out of binaries.
- Separate API base URLs, issuers, client IDs, and resources/audiences.
- Never embed production refresh tokens in debug or test builds.
- Store credentials in OS secure storage; exclude tokens from logs and unprotected backups.

A debug build signed with a test key should not be able to access production issuers or APIs by default. If production testing is required, enforce an approval workflow, separate client registration, and restricted permissions.

## Service-to-service configuration

Workloads and batch jobs also require per-environment credentials:

| Component | Development | Production |
|---|---|---|
| Client identity | `orders-worker-dev` | `orders-worker-prod` |
| Credential | Dev key/secret | Production key/certificate |
| Audience | Dev Orders API | Production Orders API |
| Scope | `orders.read` on test data | `orders.read` or required permissions on live data |
| Network | Dev network | Production network and dedicated policy |
| Audit | Dev logs | Production audit with access control |

Never use a single service account holding admin permissions across all environments. Production workloads should acquire credentials via workload identity or controlled secret managers with access limited to necessary resources.

When one service calls another, tokens must carry the audience of the target API. Never forward production tokens through test environments or vice versa. To switch audiences, use Token Exchange or a supported token-issuance mechanism with policy-enforced scope limits.

## Typed configuration and startup validation

Avoid scattering URLs and credentials across unchecked environment variables. Define an explicit configuration schema and validate it before the application accepts traffic.

Example secret-free structure:

~~~yaml
environment: staging
oidc:
  issuer: https://id.staging.example.test/
  client_id: portal-staging
  redirect_uri: https://portal.staging.example.test/oidc/callback
  post_logout_redirect_uri: https://portal.staging.example.test/logged-out
  audience: https://api.staging.example.test/
  scopes:
    - openid
    - profile
    - orders.read
  jwks_cache_seconds: 300
  client_secret_ref: secret://identity/portal/staging/client-secret
~~~

This example illustrates schema structure only. Secret values do not belong in the file. Real configurations must define data types, required fields, allowed issuers, URL schemes, redirect allowlists, scopes, and TTL bounds.

Startup checks may include:

1. Environment name belongs to the approved list.
2. Issuer matches the allowlist for that environment.
3. Discovery metadata returns the exact issuer.
4. Authorization/token/JWKS endpoints use HTTPS in shared and production environments.
5. Client ID has a matching registration at the issuer.
6. Redirect URI and post-logout redirect URI match registered entries.
7. Audience belongs to that environment's resource server.
8. Secret references point to the right namespace and the workload holds read access.
9. Zero secret values appear in config artifacts or logs.
10. Production never uses `localhost`, test hostnames, or non-production signing keys or client credentials.

If validation fails, the application must fail closed and refuse traffic. Never default missing issuers or audiences to production values.

## Selecting the environment from a trusted source

The environment must be determined by deployment manifests, workload identity, secret namespaces, or administered configuration. Never select an issuer by reading:

- Query parameters such as `env=prod`.
- Client-supplied `X-Environment` headers.
- Non-allowlisted hostnames.
- User-entered email domains.
- Unverified tenant or callback values.

If an application serves multiple tenants/issuers, maintain an administered, verified tenant-to-issuer mapping. That is selecting trust configuration per tenant, not allowing clients to pick arbitrary issuers.

Never allow production requests to trigger discovery against arbitrary URLs. Doing so risks SSRF, issuer mix-up, or trusting attacker-supplied metadata/keys.

## Managing configuration via versioning and promotion

Configuration should be managed as versioned artifacts with reviews and change history:

- Store secret-free configuration in repositories or controlled configuration management systems.
- Use schema validation and policy-as-code to catch invalid configs early.
- Review changes to issuers, audiences, redirect URIs, CORS, scopes, and key references.
- Separate secret references by environment; store secret values in a secret manager.
- Promoting artifacts across environments must include binding environment-specific values.
- Never copy staging configuration files directly to production with staging endpoints/identifiers intact.
- Record deployed config versions and approvers.
- Monitor drift between desired config and live state at authorization servers/client registrations.

The same application build artifact can be promoted from staging to production while runtime config and credentials are injected per environment. This minimizes binary differences while preserving separate trust boundaries.

## Promoting from staging to production

Before promotion:

1. Confirm the production issuer and metadata are properly governed.
2. Create or verify the dedicated production client registration.
3. Register exact production callback and post-logout URIs.
4. Verify production audience/resource and minimal scopes.
5. Configure production signing keys, client credentials, and secret references.
6. Verify cookies, CORS, TLS, session stores, and network policies.
7. Confirm production does not trust dev, test, or staging issuers/JWKS/keys.
8. Run smoke tests with authorized production accounts and data—never staging credentials.
9. Verify logs/traces contain no tokens or unnecessary PII.
10. Prepare rollback and credential revocation plans in case misconfiguration is detected.

Promotion never means moving test data or staging secrets into production. Real data is used only in production under approved access and workflows.

## Testing against cross-environment tokens

Negative tests must prove tokens from one environment cannot call another environment's APIs:

| Test case | Expected result |
|---|---|
| Dev token sent to production API | Rejected for issuer/audience mismatch |
| Staging token sent to test API | Rejected unless trust/audience was explicitly configured |
| ID token used to call resource API | Rejected; API accepts only access tokens per profile |
| Valid production token with another API's audience | Rejected |
| Right issuer token lacking client/subject scope | Rejected per authorization policy |
| Staging callback sent to production client | Authorization server rejects unregistered redirect URI |
| Dev origin calling production API with cookies | Blocked by CORS/CSRF and session policies |
| Missing issuer config at production startup | Application fails closed |
| Secret reference pointing to staging namespace in production | Deployment validation rejects |
| JWKS cache holding key from retired untrusted issuer | Tokens signed by revoked key rejected per trust update procedure |
| Client sending `environment=production` header from staging | Does not alter workload trust environment |
| Logs/traces containing `Authorization` header | Tests detect and pipeline scrubs/redacts |

Test both direct paths to resource servers and paths through gateways. If an API can be reached bypassing the gateway, the API itself must still verify tokens and enforce policies.

## Rotating and revoking credentials per environment

Production credentials require independent rotation procedures:

- Rotate client secrets/private keys per client and environment.
- Rotate signing keys with JWKS publication, overlap windows, and aligned cache policies.
- Rotate mTLS certificates prior to expiration.
- Revoke compromised credentials without impacting other environments.
- Verify all nodes, gateways, and resource servers received key/trust updates.
- Monitor how long older tokens remain accepted until TTL expires or revocation propagates to verifiers.

Do not revoke production keys just because a test key leaked if the two are truly isolated; conversely, if shared keys or misconfigured trust stores are discovered, assess the wider blast radius and treat it as a production incident.

When rotating signing keys, validators must resolve `kid` and JWKS under the right issuer. Do not remove an old key before the last valid token signed with it expires, unless the key was compromised and requires emergency revocation. During a compromise, prioritize blocking tokens signed by the compromised key and accept the impact on active login sessions.

## Rollback and handling misconfiguration

Rollback must restore a verified configuration version rather than widening trust:

- Keep previous config versions and know exact issuers/clients/audiences for each version.
- Never roll back to configs containing revoked secrets or untrusted endpoints.
- If a production callback changes, retain the old callback only for an approved migration window.
- Never temporarily add wildcard redirect URIs to fix login errors.
- Never temporarily trust all issuers/JWKS to work around token errors.
- If credentials were compromised, never roll back by restoring old credentials.
- If environments were mixed, halt sensitive traffic, isolate trust, and inspect issued tokens/sessions.

When issuer or audience mismatches occur, fail closed. Operational error messages should aid troubleshooting without exposing tokens, secrets, or personal data.

## Example: deploying the same portal in staging and production

An order management portal uses OIDC login and OAuth access tokens to call the Orders API:

1. Staging has its own issuer, client ID, callback, and audience; data consists of synthetic orders.
2. Production has its own issuer, client ID, callback, and audience; data consists of live orders.
3. The portal build artifact is identical, while runtime config is injected from each respective namespace.
4. The backend validates issuer, audience, signature, `exp`, and scopes before calling Orders API.
5. Staging tokens are accepted only by Staging Orders API. Production trusts neither staging's issuer nor its keys.
6. Production client secrets and signing keys come from production secret manager/KMS; staging pipelines have no read access.
7. Before promotion, the deployment team runs a negative test sending a staging token to production and confirms rejection.
8. Post-promotion, dashboards split metrics by environment/client ID, and logs record request IDs without tokens.
9. If a staging credential is compromised, operations revokes the staging credential without rotating production keys once trust separation is confirmed.

This design lets the same application code run across environments while keeping client identities, trust, tokens, and data isolated per environment.

## Common mistakes

- Sharing client IDs, client secrets, or signing keys between staging and production.
- Letting production trust dev/test JWKS.
- Checking signatures without checking issuer and audience.
- Using wildcard redirect URIs or `localhost` callbacks in production clients.
- Reading issuer from query parameters or client-supplied headers.
- Using generic audiences that allow cross-environment token acceptance.
- Using production secrets in CI/test or storing them in config files inside repositories.
- Allowing wildcard CORS with credentialed requests.
- Setting overly broad cookie domains that leak production cookies to test subdomains.
- Sharing session stores or token caches between staging and production.
- Automatically falling back to production endpoints when environment config is missing.
- Copying staging config verbatim to production without replacing identifiers/secret references.
- Assuming staging equals production and therefore using live credentials or data.
- Rotating keys without updating JWKS/caches across all resource servers.
- Rolling back by broadening issuers, redirect URIs, or trust stores.

## Deployment checklist

- [ ] Each environment pins and verifies its own issuer/trust configuration.
- [ ] Each environment has its own client registration and client ID.
- [ ] Redirect URIs and post-logout redirect URIs are registered strictly per environment.
- [ ] Audiences/resources are isolated and verified by resource servers.
- [ ] Production scopes/policies do not inherit overly broad permissions from test.
- [ ] Signing keys, JWKS trust, client secrets, and certificates are separated per environment.
- [ ] Secret values reside strictly in appropriate secret managers/KMS; never committed or logged.
- [ ] Cookies/session stores and CORS origins are separated per environment.
- [ ] Mobile app identifiers, signing identities, and redirect URIs match the build target.
- [ ] Workload/service identities have dedicated credentials and audiences.
- [ ] Environment selection comes from trusted deployment config, never from requests.
- [ ] Startup validation fails closed when issuer, audience, callback, or secret reference is invalid.
- [ ] Configuration supports versioning, reviews, promotion, and drift detection.
- [ ] Negative tests cover cross-environment tokens, callbacks, CORS, and secret namespaces.
- [ ] Rotation/revocation procedures exist and verify cache/JWKS propagation.
- [ ] Rollbacks never widen trust or restore revoked credentials.

## Self-check

1. Why must every environment be treated as an independent trust boundary?
2. Why is verifying a token signature without verifying issuer and audience insufficient?
3. How should client IDs, redirect URIs, and post-logout redirect URIs be separated?
4. Why must production never trust staging JWKS or signing keys?
5. What does a secret manager solve, and what remains exposed if secrets are still logged?
6. Why must issuers never be chosen from query parameters or client-supplied headers?
7. How can you prove a staging token cannot call a production API?
8. How should CORS, cookie domains, and session stores be bound per environment?
9. When rotating signing keys, why do JWKS caches and older tokens matter?
10. How does a safe rollback differ from broadening issuers/redirects/trust?

Learners master this topic when they can design independent OAuth/OIDC configuration sets for every environment, define trust boundaries, protect credentials, run cross-environment tests, and deploy or roll back without ever mixing tokens, data, or permissions between staging and production.
