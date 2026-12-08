# Authentication, token, key, and secret checklist

An API can work functionally yet still be unready for production if credentials are over-privileged, tokens are validated with missing claims, signing keys are baked into images, API keys are shared across services, or credentials cannot be revoked during an incident. Authentication and secret management must therefore be verified as part of every release, from identity flow design through the build pipeline, deployment, runtime, and rotation/revocation capability.

In the `SECURITY_API_SECURITY` module, API security is evaluated per endpoint, object, tenant, and business flow. This checklist helps development and operations teams verify who is calling the API, which principal a token represents, which services are allowed to call which services, where secrets are stored, how keys are rotated, and how to prove old credentials are no longer accepted after deployment.

## Purpose and how to use

Use this checklist during design reviews, pre-production reviews, release readiness, and after changing identity providers, signing keys, API key policies, or secret stores. Every item should be backed by evidence: config revisions, test results, deployment references, or owner confirmation. Do not mark an item passed merely because it is "configured" without verifying actual runtime behavior.

Suggested status values for each item:

| Status | Meaning |
|---|---|
| PASS | Evidence confirms the control operates in the target environment |
| FAIL | Control is missing or actual behavior fails to meet requirements |
| N/A | Not applicable; rationale and verifier must be recorded |
| BLOCKED | Cannot verify yet due to missing permissions, dependencies, or evidence |
| FOLLOW-UP | Temporary risk acceptance with clear owner and deadline |

Do not let `N/A` or `FOLLOW-UP` substitute for formal risk decisions. Items related to credential compromise, token validation, secret exposure, and least privilege must be treated as release blockers unless approved compensating controls are in place.

## 1. Identity architecture and trust boundaries

### 1.1. Identify principals and client types

- [ ] Callers are listed for each API: browser, mobile app, partner, backend service, worker, scheduler, and operator.
- [ ] User identity, client/application identity, and workload/service identity are distinguished.
- [ ] Each caller type uses an appropriate flow; a single shared credential is not used across users, partners, and internal services.
- [ ] Issuer/identity provider, resource server/audience, and owner of each trust relationship are defined.
- [ ] A trust boundary diagram exists covering Internet, edge/gateway, application, service mesh, queue/worker, and external providers.
- [ ] Private network, CORS, source IP, or HTTPS alone are not treated as sole proof of identity.
- [ ] It is defined which service validates tokens and which service enforces object/tenant authorization.
- [ ] An inventory exists for public, internal, admin, management, and machine-to-machine endpoints.

### 1.2. Environment separation

- [ ] Development, test, staging, and production use separate issuers/client registrations/credentials where appropriate.
- [ ] Production tokens are rejected in staging and vice versa, unless explicit trust federation is designed.
- [ ] API keys, client secrets, signing keys, certificates, and webhook secrets are not shared across environments.
- [ ] Test accounts and synthetic tenants have no access to production data.
- [ ] Production secrets are not mounted on developer workstations or unnecessary CI jobs.
- [ ] DNS, callback URIs, redirect URIs, and audiences are declared separately per environment.
- [ ] No default credentials or shared fallback secrets exist when environment configuration is missing.

### 1.3. Authentication does not replace authorization

- [ ] Each endpoint requires authentication matching its sensitivity level.
- [ ] Permissions are checked at action/function, object, tenant, and property levels as needed.
- [ ] Valid tokens lacking required scopes/roles are rejected.
- [ ] Callers with valid scopes attempting to access objects outside their tenant/owner scope are still rejected.
- [ ] Internal service identities do not automatically hold admin privileges or access across all tenants.
- [ ] Authorization is enforced at the service owning the resource or a policy enforcement point with full context.

## 2. OAuth 2.0 and OpenID Connect flows

### 2.1. Choose the appropriate grant

- [ ] Browser/mobile public clients use Authorization Code Flow with PKCE per current recommendations.
- [ ] Confidential backend clients protect client authentication using secrets/certificates or workload identity.
- [ ] Service-to-service calls use Client Credentials or appropriate workload identity/federation.
- [ ] Resource Owner Password Credentials grant is not used for new systems.
- [ ] Implicit Flow is not used for new SPAs/mobile apps; use Authorization Code + PKCE.
- [ ] Device Authorization Grant is used only for suitable devices with protected user codes, rate limits, and verification URIs.
- [ ] Refresh tokens are issued only when needed and include rotation/reuse detection as appropriate.
- [ ] Custom grants or token exchanges are not invented without a threat model and review.

### 2.2. Redirect URI and client registration

- [ ] Redirect URIs use exact allowlisting; broad wildcards or unsafe prefix matching are disallowed.
- [ ] Production redirect URIs use HTTPS; mobile custom URI schemes are registered and controlled appropriately.
- [ ] `state` is randomly generated, bound to the browser session, and verified on callback.
- [ ] OIDC flows use `nonce` and verify the nonce inside the ID token.
- [ ] PKCE uses `S256`; `code_verifier` is kept secret in the client and never logged.
- [ ] Authorization codes are short-lived, single-use, and bound to the client and redirect URI.
- [ ] Client secrets are never embedded in SPAs, mobile binaries, or source maps.
- [ ] Client registration does not allow users to self-add redirect URIs, scopes, or grants outside policy.

### 2.3. Distinguish ID tokens from access tokens

- [ ] ID tokens are used solely to confirm an authentication event for the OIDC client.
- [ ] Access tokens are sent to resource servers with the matching audience.
- [ ] APIs reject ID tokens submitted in place of access tokens.
- [ ] Clients do not use access tokens as proof of login to another client.
- [ ] `aud`, `iss`, `sub`, `exp`, `iat`, `nonce`, and `azp` (where applicable) claims are validated in proper context.
- [ ] Sensitive data or overly broad dynamic permissions are not placed inside ID tokens.

## 3. Access token and JWT validation

### 3.1. JWT verification rules

- [ ] Signatures are verified using keys belonging to the configured trusted issuer.
- [ ] Allowed algorithms are allowlisted by policy; algorithms are never selected from untrusted token headers.
- [ ] `alg=none` and out-of-policy algorithm downgrades are rejected.
- [ ] `iss` matches the exact configured issuer.
- [ ] `aud` contains the audience of the current API/resource server.
- [ ] `exp` and `nbf` are checked with bounded clock skew.
- [ ] `iat` is checked when policy requires rejecting overly old tokens.
- [ ] `sub`/`client_id` are interpreted according to principal type; users are not confused with clients.
- [ ] `scope`, roles, or permissions are mapped via allowlists and specific actions.
- [ ] `typ`/token profile is checked when the system uses multiple JWT types to prevent token substitution.
- [ ] `kid` is used only to select a key from a trusted JWKS; arbitrary URLs/keys from token headers are never fetched.
- [ ] Custom claims are validated for type, format, issuer, and semantics.
- [ ] Malformed tokens, invalid signatures, wrong issuer/audience, expired tokens, or tokens before `nbf` are rejected.

Never merely decode a JWT and read its claims. Decoding does not verify the signature. Never fetch keys from arbitrary `jku`/`x5u` URLs in token headers; key discovery must rely on trusted issuer configuration/JWKS URIs.

### 3.2. Lifetime and clocks

- [ ] Access tokens have short lifetimes aligned with risk and user experience.
- [ ] Clocks on issuers, resource servers, and workloads are synchronized.
- [ ] Clock skew tolerance is small, justified, and tested.
- [ ] Token expiry is checked on every request or via bounded caching.
- [ ] Tokens are not retained longer than necessary in browser storage, mobile storage, logs, or crash reports.
- [ ] Client-submitted `iat` or `exp` values outside verified tokens are never trusted for decisions.

### 3.3. Scope, audience, and tenant context

- [ ] Scopes reflect specific actions such as `invoice:read`, `invoice:create`, `file:download`.
- [ ] Tokens do not carry wildcard/admin scopes unless required by the use case.
- [ ] Audience restricts tokens to the target API; tokens issued for service A cannot be used at service B by default.
- [ ] Tenant context comes from the verified principal/authorization context, never trusting `tenantId` in body/query/headers.
- [ ] Receiving services verify delegation/actor context when an intermediary service calls on a user's behalf.
- [ ] Scopes do not replace object-level authorization; resource ownership/relationships are still checked.

### 3.4. Opaque tokens and introspection

- [ ] Resource servers call a trusted configured introspection endpoint and authenticate as a client.
- [ ] `active`, issuer, audience, scope, subject, and expiry are checked per contract.
- [ ] Introspection cache TTL aligns with revocation risk; cache invalidation is tested.
- [ ] When the identity provider/introspection endpoint is unavailable, fail-open/fail-closed behavior is decided based on endpoint risk.
- [ ] Raw opaque tokens are never logged or sent to external debugging services.

## 4. Refresh tokens, sessions, and browser credentials

### 4.1. Refresh tokens

- [ ] Refresh tokens are issued only to clients/flows requiring session persistence.
- [ ] Refresh tokens are stored in storage appropriate to the client type.
- [ ] Refresh token rotation or an equivalent mechanism is implemented.
- [ ] Reuse detection/replay response is configured and tested.
- [ ] Token families/sessions are revoked upon detecting refresh token reuse per policy.
- [ ] Refresh tokens have appropriate expiry, inactivity timeouts, and absolute lifetimes.
- [ ] Logout/revocation behavior is documented; clients clear local copies and servers invalidate per mechanism.
- [ ] Password changes are not assumed to automatically revoke all PATs, API keys, or service tokens.

### 4.2. Cookies and browser sessions

- [ ] Session cookies use `Secure`, `HttpOnly`, and appropriate `SameSite` attributes.
- [ ] Cookie `Domain`/`Path` are scoped tightly; unnecessarily broad parent-domain sharing is avoided.
- [ ] Session IDs are rotated after login and privilege elevation.
- [ ] CSRF protection is enabled for cookie-authenticated state-changing requests.
- [ ] Logout and session timeouts invalidate server-side sessions when required by the architecture.
- [ ] Long-lived access/refresh tokens are not stored in `localStorage` if the threat model requires XSS token-theft protection.
- [ ] Error pages, analytics, URLs, and browser history do not leak authorization codes or tokens.

### 4.3. Mobile and native clients

- [ ] Authorization Code + PKCE and registered redirect URIs are used.
- [ ] Tokens are stored in platform secure storage (Keychain/Keystore) as appropriate.
- [ ] Client secrets or private signing keys are not embedded in app binaries.
- [ ] Deep links/app links have verified ownership and platform interception protections.
- [ ] Logout/account removal clears tokens and local cached data per policy.
- [ ] Crash reporting/analytics do not collect tokens, cookies, or authorization headers.

## 5. API keys and partner credentials

### 5.1. API key design

- [ ] API keys represent clients/integrations and are not confused with user authentication.
- [ ] Each consumer has its own key; a single key is not shared across multiple partners/services.
- [ ] Keys have a separate non-secret public identifier/key ID for lookup and revocation.
- [ ] Secret values have sufficient entropy, are generated via CSPRNG, and are displayed only at issuance if the model requires.
- [ ] Keys are scoped to required APIs, actions, tenants, environments, and quotas.
- [ ] Expiry/rotation policy and clear ownership are established.
- [ ] Status tracking (`active`/`disabled`/`revoked`) and last-used metadata are maintained.
- [ ] A single key can be revoked without disabling unrelated integrations.

### 5.2. API key storage and verification

- [ ] Raw API keys are not stored in the database if only verification is needed.
- [ ] Hashing/HMAC appropriate to entropy and architecture is used; peppers/HMAC keys are protected in KMS/secret manager.
- [ ] Secrets are compared in a timing-safe manner where appropriate.
- [ ] Lookup uses the non-secret key ID/prefix, followed by verifying the secret value.
- [ ] Keys, query strings containing keys, or raw headers are never logged.
- [ ] Keys are transmitted only over TLS and never appear in URLs.
- [ ] Keys are not embedded in JavaScript bundles, mobile apps, or public repositories.
- [ ] API key authentication is paired with scope/resource/tenant authorization.

### 5.3. Partner onboarding and offboarding

- [ ] Partner owner and use case are verified prior to issuing credentials.
- [ ] Contract specifies audience, scopes, quotas, rate limits, support contacts, and rotation procedures.
- [ ] Sandbox and production credentials are separated.
- [ ] A revocation procedure exists for contract termination or credential compromise.
- [ ] Alerts exist for keys used outside baseline, unusual routes, or unusual regions.
- [ ] Offboarding revokes related keys, tokens, webhook secrets, certificates, and access grants.

## 6. Service-to-service and workload identity

### 6.1. Workload identity

- [ ] Each service/worker/scheduler has its own identity or identity group with a clear trust boundary.
- [ ] Workload identity/federation or short-lived certificates are preferred over static shared secrets when supported by the platform.
- [ ] If client credentials are used, client authentication and secret rotation have owners/runbooks.
- [ ] Service-to-service tokens have the target service's audience and narrow scopes.
- [ ] mTLS authenticates the peer, while the receiving service still enforces action/object/tenant authorization.
- [ ] Service accounts do not receive cluster-wide admin privileges simply by running in the cluster.
- [ ] Worker identity/permissions are kept distinct from the stored initiating user/actor identity.

### 6.2. Credential propagation

- [ ] Inbound user tokens are not forwarded to all downstream services by default.
- [ ] Token exchange/delegation uses audience and scopes tailored to each downstream service.
- [ ] `Authorization` headers are not forwarded to redirect hosts or callbacks outside the trust boundary.
- [ ] Tokens are not copied into queue messages, logs, trace baggage, or job payloads.
- [ ] Downstreams verify tokens/identities independently per the trust contract.
- [ ] Network policies and service mesh policies act as defense in depth, not replacements for authentication/authorization.

## 7. Secret management, KMS, and HSM

### 7.1. Secret storage sources

- [ ] Production secrets are stored in a secret manager/KMS/HSM or approved management mechanism.
- [ ] Secrets are not hardcoded in source code, Dockerfiles, image layers, public Helm values, unprotected Terraform state, or config repositories.
- [ ] Secrets are not in committed `.env` files, sample configs with real values, or shell history.
- [ ] Secrets are not baked into container images or build artifacts.
- [ ] Secrets are mounted/injected at runtime based on workload identity.
- [ ] Access policies restrict by service, environment, secret path, and operation (read/sign/rotate).
- [ ] Secret read permissions are separated from policy administration and audit log deletion permissions where feasible.
- [ ] Secret manager audit logging is enabled with appropriate retention.

### 7.2. Least privilege and separation of duties

- [ ] Developers cannot read production signing keys or database credentials by default.
- [ ] CI build jobs cannot read production secrets if they only need to build artifacts.
- [ ] Deployment identities can read only secrets needed for their corresponding workload/environment.
- [ ] Application runtimes can only read secrets; private keys cannot be exported if KMS sign/decrypt APIs can be used.
- [ ] Permissions to create keys, sign tokens, rotate keys, and modify trust policies are appropriately separated.
- [ ] Break-glass access requires approval, time limits, auditing, and post-use review.

### 7.3. KMS/HSM and key material

- [ ] Signing/encryption keys are generated and stored in KMS/HSM when risk requires.
- [ ] Private keys are non-exportable if the use case supports signing via KMS/HSM.
- [ ] Key policies restrict principals, operations, regions, and environments.
- [ ] Key aliases/versions/owners/purposes/algorithms are inventoried.
- [ ] Backup, disaster recovery, and key deletion follow controlled procedures.
- [ ] Key rotation does not break decryption of old data if encryption keys are used for data-at-rest; a separate re-encryption plan exists.
- [ ] Key deletion includes an appropriate retention/grace period and cannot be performed by a single operator outside policy.

### 7.4. Secret format and metadata

- [ ] Secrets track owner, purpose, consumers, environment, `created_at`, `last_rotated_at`, and expiry/rotation target.
- [ ] Secret versions are managed; workloads read explicit versions or aliases per the rollout plan.
- [ ] Secret values are never placed in resource names, labels, annotations, tags, or metrics.
- [ ] A single secret is not reused across unrelated purposes.
- [ ] Secrets are never copied into support bundles, crash dumps, or debug endpoints.

## 8. Rotation, revocation, and emergency response

### 8.1. Routine rotation

- [ ] A rotation schedule exists based on credential type and risk level.
- [ ] Consumers are inventoried prior to rotation.
- [ ] Procedures to create new credentials, update consumers, verify, and revoke old credentials are documented.
- [ ] If overlap is required, the overlap window has a bounded duration, owner, and deadline.
- [ ] Consumers are verified using the new key ID/version; raw secrets are never printed to verify.
- [ ] Old credentials are revoked once migration completes.
- [ ] Multi-region, replica, scheduled job, and disaster recovery consumers are tested.

### 8.2. Revocation behavior

- [ ] Mechanisms exist to revoke access tokens/opaque tokens/sessions per the architecture.
- [ ] Refresh token family/reuse behavior is defined.
- [ ] JWT revocation strategy is explicitly stated: short expiry, denylist, session version, introspection, or key invalidation.
- [ ] API keys have an endpoint/console/automation to disable by key ID.
- [ ] Certificate revocation and trust bundle update procedures exist.
- [ ] Webhook signing secrets have key versioning/overlap policies.
- [ ] JWKS, introspection, session, and gateway cache TTLs are known and tested.
- [ ] Long-lived connections and background jobs have policies for credential revocation.

### 8.3. Emergency rotation drill

- [ ] Runbooks exist for leaked API keys, client secrets, refresh tokens, signing keys, and certificates.
- [ ] Incident commander, credential owner, and platform owner are identified.
- [ ] Emergency revocation permissions exist and remain audited.
- [ ] A method exists to verify old credentials are rejected across all verifiers/regions.
- [ ] An outage plan exists if signing keys or shared client credentials must be invalidated immediately.
- [ ] A procedure exists to query usage, data access, and persistence during the exposure window.
- [ ] Periodic drills use sentinel/test credentials, never real production secrets.

## 9. CI/CD and build pipelines

### 9.1. Source and dependency checks

- [ ] Secret scanning runs on commits/PRs and repository history per policy.
- [ ] Pipelines fail or trigger an approval gate when potentially active secrets are detected.
- [ ] Environment variables, credential files, or full runtime configs are not echoed in build logs.
- [ ] Shell tracing/debug mode is disabled for commands handling secrets.
- [ ] Test fixtures use dummy credentials; production tokens are never used to run integration tests.
- [ ] Secret scanning includes sentinel tests to confirm scanners and masking work.

### 9.2. Build artifacts

- [ ] Container images, source maps, frontend bundles, packages, and debug symbols contain no secrets.
- [ ] Build artifacts contain no `.env` files, private keys, service account JSONs, or token caches.
- [ ] Image layer history contains no secrets removed in subsequent layers.
- [ ] Artifact registry access is restricted and audited.
- [ ] Build outputs and SBOM/provenance contain no credentials or secret-bearing environment values.

### 9.3. Deployment identity

- [ ] CI deployments use a dedicated identity with minimal scope.
- [ ] OIDC/workload federation from CI to cloud is preferred over long-lived static cloud access keys where feasible.
- [ ] Federated tokens restrict issuer, subject/repository/branch/environment conditions, and audience.
- [ ] Pull requests from forks/untrusted branches cannot read production secrets.
- [ ] Production deployments enforce appropriate approvals/branch protections.
- [ ] Rollback pipelines do not require reusing revoked credentials or old secrets.

## 10. Deployment configuration and startup behavior

### 10.1. Resource server configuration

- [ ] Issuer URI, audience, and JWKS/introspection endpoints come from managed config, never from requests.
- [ ] Allowed algorithms, clock skew, and token profiles are explicitly configured.
- [ ] TLS verification is enabled for issuer, JWKS, introspection, and secret manager connections.
- [ ] No unintended `permitAll` or fallback authentication exists on production routes outside policy.
- [ ] Startup/readiness fails if mandatory trust configuration is missing or invalid.
- [ ] Tokens, secrets, or private configs are not printed when startup validation fails.
- [ ] Key/JWKS refresh enforces timeouts, retry/backoff, and cache limits.

### 10.2. Runtime secret injection and rotation

- [ ] Workloads receive the correct secret version for the environment.
- [ ] File mounts/volumes have minimal permissions; never world-readable.
- [ ] Secrets are not exposed via environment dumps, actuator/config endpoints, or diagnostics.
- [ ] If secret rotation requires restart/reload, the mechanism and propagation time are known.
- [ ] Applications do not retain old secrets indefinitely after rotation.
- [ ] Secret manager outage behavior is decided: fail startup, use TTL-bounded cached version, or degrade per risk.
- [ ] Secret values are never written in health/readiness output.

### 10.3. No insecure fallback

- [ ] Development signing keys or default API keys are never used when JWKS/secret manager is unreachable.
- [ ] Signature validation is never disabled to restore availability.
- [ ] `alg=none`, tokens missing audience, or unknown issuers are never accepted in fallback mode.
- [ ] mTLS never falls back to plaintext or anonymous service calls when certificate errors occur.
- [ ] Fallbacks apply only to approved endpoints/use cases, with strict bounds and alerts.

## 11. Pre-deployment verification

### 11.1. Authentication negative test cases

- [ ] Missing credentials: `401` or contract-defined response.
- [ ] Malformed/empty credentials: safely rejected.
- [ ] Expired or not-yet-valid (`nbf`) tokens: rejected.
- [ ] Invalid JWT signature or unknown key: rejected.
- [ ] Wrong issuer/audience: rejected.
- [ ] Wrong token type (ID token instead of access token): rejected.
- [ ] Missing scope: rejected per contract.
- [ ] Revoked/expired API key: rejected.
- [ ] Refresh token reuse: triggers detection/family revocation policy.
- [ ] Expired/revoked/wrong-SAN certificates: handshake or auth rejected.

### 11.2. Authorization and identity boundary tests

- [ ] User in the correct tenant accesses their own resources successfully.
- [ ] User in a different tenant cannot read/modify out-of-scope objects.
- [ ] Valid service identity missing action scope is rejected.
- [ ] Service with scope but invalid resource/tenant is still rejected.
- [ ] Spoofed `X-User-Id`, `X-Tenant-Id`, `X-Internal-Caller` headers do not change the principal.
- [ ] Tokens issued for API A cannot be used at API B.
- [ ] Internal routes do not bypass auth when called via direct origin.
- [ ] Admin actions require dedicated permissions, audit logging, and approval where needed.

### 11.3. Rotation/revocation tests

- [ ] New keys are accepted after rollout.
- [ ] Old keys are rejected after the revocation point.
- [ ] JWKS/caches across all regions update properly.
- [ ] Tokens signed with old signing keys are handled per emergency policy.
- [ ] Old refresh tokens cannot mint new access tokens after revocation.
- [ ] Consumers/workers/schedulers no longer use old credentials.
- [ ] Rotation does not alter credentials in other environments.

### 11.4. Secret exposure tests

- [ ] Secret sentinels do not appear in application/gateway/CI logs.
- [ ] Secrets do not appear in container images, source maps, or artifacts.
- [ ] Actuator/debug/health endpoints do not return secrets/sensitive config.
- [ ] Exceptions, trace attributes, baggage, and analytics contain no tokens/cookies.
- [ ] Support bundles/crash reports contain no out-of-policy credentials.

## 12. Rollout, canary, and rollback

### 12.1. Phased rollout

- [ ] Deploy new trust configurations/key sets before switching issuers/consumers per protocol order.
- [ ] Canary verifies new tokens, sensitive routes, and downstream services.
- [ ] Monitor `401/403`, token validation errors, JWKS refresh, secret fetch failures, and latency.
- [ ] Verify all regions/replicas/workers and scheduled jobs.
- [ ] Assign an owner and post-rollout observation window.
- [ ] Revoke old credentials on schedule without leaving indefinite overlaps.

### 12.2. Safe rollback

- [ ] Application rollback does not restore compromised secrets.
- [ ] Config rollback does not reintroduce compromised signing keys into the trust set.
- [ ] A token/key version compatibility plan exists across releases.
- [ ] If old keys must be temporarily accepted during normal migration, an expiry and approval exist; emergency compromises must follow a separate policy.
- [ ] Never roll back by disabling authentication, signature validation, or authorization.
- [ ] If safe recovery is impossible, disable high-risk routes/features and notify owners.

## 13. Runtime monitoring and alerting

- [ ] Track authentication successes/failures by route, client, and credential ID.
- [ ] Track token issuer/audience/scope mismatches.
- [ ] Alert when revoked keys/tokens are attempted or requests succeed after revocation.
- [ ] Track refresh token reuse, client secret failures, and certificate revocation events.
- [ ] Track secret manager/KMS reads, signs, decrypts, policy changes, and unusual principals.
- [ ] Alert when API keys/client secrets/service accounts are created outside standard workflows.
- [ ] Track key rotation age, upcoming expirations, and certificate expirations.
- [ ] Track auth failure spikes, brute force, credential stuffing, and unusual geographies/networks.
- [ ] Track service-to-service calls from workloads outside the allowlist.
- [ ] Log events include request ID/trace ID and credential ID; never log raw secrets.
- [ ] Metrics never use tokens, user IDs, or raw keys as unbounded-cardinality labels.
- [ ] Runbooks and accountable owners are linked to alerts.

## 14. Release evidence and ownership

Each release should retain at minimum:

| Evidence | Required contents |
|---|---|
| Identity design | Principals/clients/workloads, issuer, audience, flows, and trust boundaries |
| Token validation tests | Positive/negative cases, algorithm/issuer/audience/scope/expiry |
| Authorization tests | User/service, tenant/object/property, and expected decisions |
| Secret inventory | Credential ID/alias, owner, consumers, environment, expiry/rotation target; no values |
| Rotation evidence | Old/new key versions, rollout time, revocation verification, and cache propagation |
| CI/CD scan | Secret scan results, artifact inspection, and pipeline identity |
| Deployment config | Revision/fingerprint and config validation results; no secrets attached |
| Runtime smoke test | Post-deploy authentication, authorization, and downstream calls |
| Monitoring | Dashboard/alert owners, test alerts, and runbook links |
| Approval | Service owner/security/platform sign-off and any risk exceptions |

Assign specific owners, deadlines, and verification criteria for every follow-up. Never store raw tokens/API keys in release evidence. Use key IDs, secret versions, certificate serials, or safe fingerprints.

## 15. Quick checklist before enabling production traffic

- [ ] Trust boundaries, caller inventory, and identity owners are clear.
- [ ] OAuth/OIDC flows match client types; redirect URIs, `state`, `nonce`, and PKCE are tested.
- [ ] Resource servers verify signature, issuer, audience, expiry, token type, and scopes.
- [ ] APIs reject ID tokens used as access tokens.
- [ ] Access/refresh token lifetimes, rotation, and revocation have policies.
- [ ] API keys are per-consumer, narrowly scoped, with key IDs and revocation paths.
- [ ] Workload identities/service accounts are dedicated without shared admin secrets.
- [ ] Secrets reside in secret manager/KMS/HSM, never in source/images/logs/artifacts.
- [ ] CI/CD identities follow least privilege; untrusted PRs cannot read production secrets.
- [ ] JWKS/introspection/cache/secret refresh behavior is tested.
- [ ] Key rotation and emergency revocation have owners/runbooks.
- [ ] Negative authn/authz tests pass; cross-tenant and direct-origin access are tested.
- [ ] Secret sentinels do not appear in logs/traces/CI artifacts.
- [ ] Canary rollout, monitoring, and rollback plans are ready.
- [ ] Old/temporary credentials are revoked after migration.
- [ ] Release evidence and risk exceptions are stored in an access-controlled location.

## 16. Release decision

Before opening production traffic, the accountable person must confirm:

| Question | Approval condition |
|---|---|
| Who can call the API? | Principal and client identities verified; no unapproved shared credentials |
| Is the token meant for this API? | Issuer, audience, signature, time, and token profile verified |
| What can the caller do? | Scope/function/object/tenant authorization tested |
| How are secrets protected? | Secret store, least privilege, no source/image/log exposure |
| Can they be rotated/revoked? | Owners, runbooks, cache propagation, and verification established |
| What if a credential leaks? | Incident path, evidence, blast-radius queries, and recovery ready |
| Is the release observable? | Logs/metrics/alerts include credential IDs and request correlation without secrets |

If any answer is unclear, mark it BLOCKED or record a risk exception with an approver, scope, compensating controls, and deadline. Do not treat a successful deployment as proof of secure authentication and secret management.

## Conclusion

Authentication, tokens, keys, and secrets must be verified across the entire deployment lifecycle: flow design, token validation, scope issuance, secret storage, artifact building, runtime injection, rotation/revocation, and post-deploy monitoring. A release is ready only when credentials have clear owners and scopes, verifiers validate issuer/audience/signature properly, secrets are never leaked, old credentials can be invalidated, and actual call paths have been tested. Retain this checklist alongside release evidence so subsequent deployments can re-verify controls rather than relying on assumptions.
