# Authentication errors and authorization errors

## 1. Distinguish accurately to handle properly

Authentication errors and authorization errors can both block a request, yet they answer two different questions:

- **Authentication:** does the system have sufficient trusted evidence to accept the caller's identity or session for this request?
- **Authorization:** is the principal, within the established context, permitted to perform this action on this resource, in this tenant, under current conditions?

A valid access token does not grant permission to read every profile. Conversely, public resources may permit unauthenticated users under explicit policy. Classify endpoint types before deciding whether authentication is mandatory.

In a security requirements design module, the goal is not merely memorizing "401 or 403." You must specify error-detection conditions, action-blocking points, public disclosure levels, client actions, investigative evidence, and tests for when control mechanisms themselves fail.

This lesson uses a multi-tenant e-learning platform as an example. Learners access profiles and submissions; instructors grade within assigned classes; tenant admins administer their organizations. Codes, thresholds, and durations below are illustrative choices to be locked per real system.

## 2. Decision model before choosing error messages

### 2.1. Three internal outcomes to keep distinct

| Outcome | Meaning | Behavior toward protected operation |
|---|---|---|
| `ALLOW` | Sufficient grounds and policy permits | Execute only granted action, data, and scope |
| `DENY` | Determined that conditions are not met | Do not execute protected effects |
| `INDETERMINATE` or `ERROR` | Cannot establish a reliable result due to error or missing control data | Never auto-allow; classify as technical error for proper handling |

The latter two must never turn into access rights. However, they do not share the same cause and must not be lumped into "user entered wrong password" in audits or investigations.

For example, a token determined to be expired is an invalid verification outcome. An unreachable introspection service means status cannot be verified by the active method. Neither call both "token revoked," nor let the second through for lack of a denial.

### 2.2. Context used for authorization

A decision may depend on:

```text
subject + action + resource + tenant + environment + policyVersion
```

Here, `subject` and tenant come from verified context; `action` maps from the real operation; `resource` binds to the exact target object; environmental conditions may include time, resource state, or authentication assurance level.

Never trust client-asserted `userId`, `role`, `tenantId`, or `isAdmin`. Client-proposed values must be cross-checked against server-side relationships and authority before use.

### 2.3. Block the behavior, not just change the response

Returning `403` after reading and sending data, writing changes, exporting files, or queueing side-effecting jobs fails authorization requirements.

Define the protected boundary: prior to disclosing data or creating unauthorized effects. For multi-step operations, re-checking or transactional binding may be needed to avoid permissions or state shifting between check time and use time.

OWASP recommends deny by default and checking permissions on every request. Specifications must name enforcement points and access paths to cover so this principle becomes verifiable. [OWASP: Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)

## 3. Turning the threat model into requirements

| Risk ID | Scenario | Requirement direction |
|---|---|---|
| R-AA-01 | Invalid token still has claims read to build principal | Establish trusted identity only after required checks; never grant rights from unverified data |
| R-AA-02 | Logged-in user swaps IDs to read another person's submission | Object- and relationship-level authorization, not just login checks |
| R-AA-03 | Tenant A admin accesses tenant B data | Enforce tenant binding in queries, decisions, and export paths |
| R-AA-04 | Policy service or verifier fails and app allows through | Never permit on indeterminate outcomes; emit proper technical errors and audits |
| R-AA-05 | Authn or authz errors leak accounts, resources, or roles | Context-driven disclosure policy; verify body, headers, timing, and behavior |
| R-AA-06 | Caches retain grants after permission revocation | Bound staleness, invalidate, and measure revocation latency |
| R-AA-07 | Clients refresh infinitely or resend actions after errors | Separate authn failures, missing rights, and unknown outcomes; bounded conditional retries |
| R-AA-08 | Gateway checks, yet downstream trusts identity headers from any source | Explicit trust boundaries and internal caller authentication |
| R-AA-09 | Logs record tokens, cookies, or forged claims as verified identities | Minimal audits; separate verified data from self-asserted data |
| R-AA-10 | Downloads, batches, background jobs, or legacy endpoints skip checks | Inventory access paths; enforce checks at each type's execution point |

Every risk must trace to requirements, architectural decisions, and evidence. Installing one middleware alone does not prove all paths are protected.

## 4. Classifying authentication errors by mechanism

### 4.1. Common scenarios

| Condition | Internal conclusion | Required handling |
|---|---|---|
| Protected endpoint missing credentials | Required authentication proof absent | Block operation; respond per endpoint mechanism |
| Wrong credentials or token determined invalid | Authentication failed | Create no trusted principal; return no secrets or detailed internal causes |
| Session expired or invalidated | Session no longer accepted per policy | Stop using session; client follows defined re-authentication flow |
| Mandatory authentication step incomplete | Current flow prerequisites unmet | Never treat partial/step-up-pending sessions as fully privileged |
| Dependency needed for verification unreachable | Outcome indeterminate | Never let through; reflect appropriate technical error |
| Request to declared public resource | Identity not strictly required | Serve only public portion; never accidentally attach private data |

Do not apply one error code across all mechanisms. Resource servers taking OAuth Bearer tokens, token endpoints, cookie-based login pages, and service-to-service links have different contracts.

### 4.2. Well-formed tokens are not necessarily valid

A JWT whose payload decodes cleanly is not automatically accepted. Verification specifications must cover active profile rules such as issuer, audience, expiration, token type, and cryptographic authenticity via accepted mechanisms.

Never accept ID tokens, tokens meant for other services, or self-asserted claims as endpoint access tokens. Algorithms, key sources, clock-skew policies, and key-refresh behaviors must be defined rather than letting clients pick trust anchors.

If caching keys or verification results, specify when cached data remains acceptable. Never treat losing contact with the issuer as grounds to skip signatures, skip expiration, or cache indefinitely.

### 4.3. Do not disclose account status outside permissions

In public login or recovery flows, messages like "account does not exist," "correct password but locked," or "pending approval" can reveal data for account enumeration.

OWASP notes that messages, statuses, and timing can all create distinguishing signals. Response policies must cover the protected case set, not just swap identical UI copy. [OWASP: Authentication and Error Messages](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#authentication-and-error-messages)

Details may belong in authorized internal audits, yet self-asserted values from failed auth requests must never be recorded as verified identities. Distinguish verified principals from caller-asserted claims.

## 5. Authorization errors and permission to know resource existence

### 5.1. Authenticated callers can still be denied

Reasons include missing scopes, missing object relationships, wrong tenant, action outside role, data outside assigned scope, or unmet policy conditions.

Never equate authorization with roles. An instructor can grade assigned class submissions without reading every submission system-wide. A tenant admin must still be confined to their own tenant.

Never equate scopes with final permissions. A scope authorizing an action group does not prove access to specific objects; relationship, tenant, and condition checks still apply.

### 5.2. Permission to know existence is part of policy

A caller lacking rights to read record B may also lack rights to know B exists. An error saying "submission belongs to Nguyen Lan in tenant B" leaks data even without returning the submission body.

RFC 9110 permits returning `404` instead of `403` when hiding forbidden resource existence. Decide when this applies and inspect non-status signals too. [RFC 9110: HTTP Semantics](https://www.rfc-editor.org/info/rfc9110/)

Do not mechanically use `404` for every authorization failure. Where users are permitted to know existence, `403` with safe guidance can be more helpful. Consistency with the threat model is what matters.

### 5.3. Condition failures and step-up authentication needs

An authenticated principal may lack the assurance level demanded by a sensitive operation. Provide a step-up flow and challenge per chosen mechanism, with clear scope and duration.

Never assume refreshing an access token solves missing permissions or missing assurance levels. Clients must recognize contract-permitted actions instead of repeatedly re-logging in when users genuinely lack permissions.

If policy-service errors prevent knowing whether conditions are met, that is a technical evaluation failure, not proof the user lacks a specific role.

## 6. Response contract for HTTP APIs

### 6.1. Separating HTTP semantics from internal causes

| Scenario | Directional response | Limits |
|---|---|---|
| Missing required proof for protected endpoint | `401` with matching challenge | Do not default to Bearer for every auth mechanism |
| Bearer token determined invalid | `401`, `invalid_token` per profile | Omit algorithms, keys, or detailed verification reasons |
| Malformed Bearer request per protocol | May return `400` with `invalid_request` | Separate request-syntax errors from invalid tokens |
| Token lacks required scope | `403`, `insufficient_scope` per profile | Never infer every object-level error is missing scope |
| Missing object or action permission | `403` or `404` per disclosure policy | Never list out-of-scope data, roles, or tenants |
| Unverifiable due to dependency error | Contract `5xx`, e.g., `503` for temporary unavailability | Still block action; never mislabel credentials as definitely invalid |

RFC 6750 defines OAuth Bearer resource-server errors: `invalid_request`, `invalid_token`, and `insufficient_scope`. When requests carry no credentials, guidance avoids adding unnecessary error codes or auth error details to challenges. Apply strictly within that protocol's scope. [RFC 6750: Bearer Token Usage, Section 3.1](https://www.rfc-editor.org/info/rfc6750/)

For `401` responses, HTTP requires `WWW-Authenticate` carrying a resource-appropriate challenge. Never just put a number in the body or return `200` with "unauthorized." [RFC 9110: HTTP authentication](https://www.rfc-editor.org/info/rfc9110/)

### 6.2. Bearer examples at the resource server

Requests lacking credentials can receive a minimal response:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="learning-api"
Cache-Control: no-store
Content-Length: 0
```

For tokens determined invalid, the sample system may return:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="learning-api", error="invalid_token"
Content-Type: application/json
Cache-Control: no-store

{
  "code": "AUTHENTICATION_REQUIRED",
  "message": "Unable to authenticate request. Please follow the application's authentication guidance.",
  "requestId": "req-test-012"
}
```

When a token is valid yet lacks scope for a disclosable operation:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="learning-api", error="insufficient_scope"
Content-Type: application/json
Cache-Control: no-store

{
  "code": "ACCESS_DENIED",
  "message": "You do not have permission to perform this operation.",
  "requestId": "req-test-013"
}
```

Bodies, app codes, and request IDs are illustrative designs, not RFC 6750 mandatory fields. Never place raw tokens, cookies, sensitive claims, or internal roles into `message` or `error_description`.

If disclosing required scopes, ensure they fit contract and knowledge permissions; never dump full policies into headers. For example, missing scopes never override `404` existence-hiding policies for objects.

### 6.3. Do not mix errors across distinct components

Token endpoints use token-protocol-specific codes. Never copy resource-server errors straight into login endpoints or treat every OAuth error as `401`.

If an API uses its own service credentials to call an upstream and the upstream rejects them, the end user does not necessarily have an auth error. Never convert an upstream `401` straight into prompting the end user to log in again. Classify service errors and return an appropriate public level while keeping operational details internal.

Web flows may redirect to login per contract, whereas APIs need machine-readable responses. Never serve unexpected login HTML to clients expecting JSON. Post-login return URLs must be controlled to prevent open redirects from arbitrary parameters.

## 7. Designing enforcement points and handling technical errors

### 7.1. Decision chain for authentication-required endpoints

```mermaid
flowchart TD
    R[Request to protected endpoint] --> N[Verify authentication evidence]
    N -->|Invalid or missing| C[Challenge or safe authn error]
    N -->|Indeterminate due to error| E[Block action and return technical error]
    N -->|Valid| A[Evaluate action, object, and tenant]
    A -->|DENY| D[403 or 404 per policy]
    A -->|ERROR| E
    A -->|ALLOW| B[Execute with required permission bindings]
```

Public resources need separate rules so they never accidentally pass through permissive paths if auth fails. The diagram also does not mean all business data may be read in full just to evaluate permissions; metadata queries must be bounded.

### 7.2. Illustrative pseudocode

```text
function handleProtectedRequest(request):
    requestId = serverControlledRequestId(request)
    authn = authenticateUsingConfiguredMechanism(request)

    if authn.isIndeterminate:
        recordSafeControlFailure(requestId, "AUTHN_DEPENDENCY_ERROR")
        return publicControlUnavailableResponse(requestId)

    if not authn.isAccepted:
        recordSafeAuthenticationFailure(requestId, authn.safeReason)
        return authenticationResponseForMechanism(authn, requestId)

    context = buildTrustedContext(authn)
    action = mapEndpointToApprovedAction(request)
    resourceScope = resolveResourceWithinTrustedScope(request, context)
    decision = evaluateAuthorization(context, action, resourceScope)

    if decision.isIndeterminate:
        recordSafeControlFailure(requestId, "AUTHZ_EVALUATION_ERROR")
        return publicControlUnavailableResponse(requestId)

    if not decision.isExplicitAllow:
        recordProtectedDenial(context, action, decision.safeReason, requestId)
        return deniedResponseUnderDisclosurePolicy(context, requestId)

    return executeProtectedOperationWithRequiredBinding(
        context, action, resourceScope, decision
    )
```

This pseudocode focuses on security boundaries, not a complete library. Basic input checks remain necessary, provided they never emit responses leaking private data ahead of authorization.

`executeProtectedOperationWithRequiredBinding` must handle operation concurrency requirements, such as transactional conditions or version checks when permissions depend on changing state. Calling a check once does not solve all TOCTOU races.

### 7.3. Never catch every error into 401 or 403

A `catch` around authentication can intercept timeouts, parser bugs, programming defects, and invalid credentials alike. Turning them all into `401` forces users into futile re-logins and hides infrastructure outages.

Similarly, a database error while fetching policy attributes does not prove the user lacks permissions. Public responses may stay brief and hide dependencies, yet internal classification must stay accurate for monitoring and remediation.

Never fall back to `ALLOW`. If using cached or local policy fallbacks, specify trusted origin, version, max age, action scope, and usage rules. That is a designed backup control, not dropping controls on failure.

### 7.4. Covering multiple layers and execution paths

Gateways may validate credentials, yet downstream services must know why forwarded context is trustworthy. Identity headers must never be accepted from the public Internet as if issued by the gateway.

Permissions must cover legacy APIs, batches, GraphQL if present, file downloads, export links, and background tasks—not just UI buttons or primary controllers.

For background jobs, specify whether they run under service authority or delegated user authority. Delegation scope, duration, evaluation timing, and permission-change behavior must become explicit requirements. Never store user tokens indefinitely in job payloads.

## 8. Client behavior, caching, and revocation effectiveness

### 8.1. Clients must distinguish remediation paths

| Public outcome class | Specifiable client behavior | Behavior to avoid |
|---|---|---|
| Mechanism auth required | Refresh or log in per contract with limits | Infinite refresh loops or sending credentials to unverified targets |
| Missing permissions | Show denial and proper support/access request path | Assuming re-login always fixes it |
| Step-up auth required | Launch defined challenge flow | Swapping client-side roles or doing routine token refresh |
| Resource absent in published scope | Show unavailable state per contract | Probing other endpoints to hunt unauthorized resources |
| Controls temporarily unavailable | Show service error; retry per operation nature | Wiping user session or failing over to unchecked endpoint |

When concurrent requests hit token errors, clients may coordinate a single refresh instead of racing multiple requests. After permitted attempts, exit the loop and guide the user rather than retrying infinitely in the background.

Replaying side-effecting operations must obey idempotency and known state. If errors stem from intermediaries or dropped connections, never assume non-execution simply because the client saw an auth-related error.

### 8.2. Response caches and decision caches are two separate layers

Response caches can serve person A's errors to person B. Decision caches can retain revoked permissions. Both require proper keys, scopes, TTLs, and invalidation mechanisms.

Never cache permission-dependent responses solely by URL without principal and tenant. Authorization decision caches may also need action, resource, relevant attributes, policy version, and permission version.

An unexpired JWT can hold stale roles. If rapid revocation is required, design matching revocation checks rather than promising "instant" revocation upon database updates while services still trust old claims.

### 8.3. Writing measurable revocation thresholds

Example: for profile reads in the sample system, permissions revoked at the authoritative source at $t_0$ must stop issuing new allow decisions across all relevant enforcement points within at most 30 seconds. High-risk privileged operations may require consistent source checks rather than tolerating the same cache window.

30 seconds is an illustrative target, not a universal safety level. Specifications must state measurement methods, enforcement points, behavior on missed updates, and limits regarding already-started requests or already-sent bytes.

If cache validity cannot be proven within acceptable rules, never fall back to an old grant by default. After restores or rollbacks, re-verify permission and policy state before reopening protected flows.

## 9. Requirements suite with acceptance criteria

| ID | Sample requirement statement | Acceptance criteria and evidence |
|---|---|---|
| REQ-AA-01 | Every endpoint must declare public vs protected status, auth mechanism, action, and authz scope. | Cross-check inventory against all access paths; new unconfigured endpoints never get default access. |
| REQ-AA-02 | Build trusted principals solely from profile-verified evidence; self-asserted claims or headers grant no rights. | Test invalid tokens, wrong audiences, wrong issuers, and spoofed headers; zero protected operations execute. |
| REQ-AA-03 | Every protected request verifies action, object, and tenant per policy; only explicit ALLOW executes. | Use valid principals with wrong role, relationship, tenant, or action; forbidden paths yield zero effects. |
| REQ-AA-04 | Indeterminate authn or authz errors never fall back to ALLOW or mislog as definitive credential errors. | Inject dependency and policy faults; actions blocked, responses and audits accurately classified. |
| REQ-AA-05 | Responses obey protocol mechanisms, including proper 401 challenges and scoped Bearer mappings. | Test missing credentials, malformed Bearer requests, `invalid_token`, and `insufficient_scope`; consistent status, headers, bodies. |
| REQ-AA-06 | Public content limits enumeration of accounts, objects, and policies per defined knowledge rights. | Compare auth error groups, cross-tenant IDs, nonexistent IDs across body, headers, redirects, and timing distributions. |
| REQ-AA-07 | Denials or control errors occur prior to disclosure and protected effects; races follow locked boundaries. | Inspect data, mutations, jobs, and files on error; do not rely solely on final status codes. |
| REQ-AA-08 | Clients handle re-auth, missing rights, step-up, and service errors distinctly; refreshes are bounded. | Test concurrent 401s, 403, and 503; zero refresh loops, spurious logouts, or blind side-effect resends. |
| REQ-AA-09 | Permission revocations and policy updates have measured propagation bounds covering caches and enforcement points. | Measure from $t_0$ to new decisions per instance; test missed updates, cache expiry, and restores. |
| REQ-AA-10 | Audits omit credentials; self-asserted data and verified identities remain distinguishable. | Fixture tokens, cookies, and spoofed claims stay out of profile-prohibited logs; audits never label unverified claims as verified actors. |
| REQ-AA-11 | Gateways, services, download paths, and workers enforce exact trust boundaries and permissions. | Call services directly, tamper headers, reuse old links, and run jobs post-revocation; controls hold. |
| REQ-AA-12 | Upstream errors on service credentials never turn into end-user authentication prompts. | Reject service-to-service credentials; clients are not wrongly asked to refresh sessions, alerts route to responsible owners. |

Each requirement needs an owner, evidence, and version scope. Terms like "block," "revoke," or "do not disclose" must bind to observable behavior rather than middleware names or dashboard statuses.

## 10. Test design by identity, permissions, and control state

### 10.1. Build a permission matrix before testing error codes

Fixtures must express meaningful relationships, not just `USER` and `ADMIN` roles:

| Test principal | Action and scope | Expected outcome per sample policy |
|---|---|---|
| Learner A in tenant A | Read own submission | ALLOW if resource and conditions valid |
| Learner A in tenant A | Read Learner B's submission | DENY by relationship, even in same tenant |
| Instructor assigned to class A1 | Grade submission in class A1 | ALLOW per action permissions and gradable state |
| Same instructor | Grade unassigned class A2 | DENY; never treat instructor role as global |
| Tenant A admin | Granted admin action in tenant A | ALLOW within defined scope |
| Tenant A admin | Corresponding action in tenant B | DENY; leak no tenant B attributes outside rights |
| Integrating service | Dedicated workload-granted task | ALLOW solely for granted action, resource, and tenant |

Each scenario needs variants for valid, invalid, missing, expired credentials, and indeterminate control states. Never run only happy paths with admin tokens.

### 10.2. Test case matrix

| Test case | Setup or action | Expected result |
|---|---|---|
| TC-AA-01 | Call protected endpoint without credentials | No execution; proper mechanism challenge without extra out-of-profile auth details |
| TC-AA-02 | Call declared public endpoint unauthenticated | Serves only public portion without demanding unnecessary identity or attaching private data |
| TC-AA-03 | Token with bad signature, issuer, audience, or type | No trusted principal created; zero permissions granted from readable claims |
| TC-AA-04 | Token at expiration and locked clock-skew boundaries | Exact boundary enforcement; no silent per-instance relaxation |
| TC-AA-05 | Malformed Bearer request vs invalid token | Classified per protocol; never lumped into meaningless catch |
| TC-AA-06 | Valid token lacking required scope | Denied per contract; never self-elevates scope or permissions |
| TC-AA-07 | Sufficient scope but wrong owner or relationship | Still DENY at object level; never rely on scope alone |
| TC-AA-08 | Tamper tenant in URL, body, header, or object ID | Zero cross-tenant access across reads, writes, lists, exports, or metadata |
| TC-AA-09 | Policy service, introspection, or attribute source fails | Never ALLOW; accurate technical classification with zero dependency leaks |
| TC-AA-10 | Cached grant past acceptable bounds during primary outage | Never continues indefinitely; applies approved fallback |
| TC-AA-11 | Revoke permissions while multiple instances serve | New decisions halt ALLOW within bound; not just one instance updated |
| TC-AA-12 | Stale role in token or queued job after permission change | Meets revocation and delegation rules; never trusts stale state blindly |
| TC-AA-13 | Call downstream service directly with forged identity headers | Distrusts context outside verified boundaries |
| TC-AA-14 | Client receives multiple 401s, a 403, or a 503 control error | Refreshes, notifies, and retries per type; zero loops or misattributed session drops |
| TC-AA-15 | Upstream rejects service credentials | Never tells end user to re-authenticate |
| TC-AA-16 | Unauthorized ID vs nonexistent ID | Matches disclosure policy across body, status, headers, redirects, and chosen signals |
| TC-AA-17 | Tokens, cookies, and spoofed claims hit error paths | Stay out of responses and out-of-profile logs; spoofed claims never become verified actors |
| TC-AA-18 | Error or DENY before multi-step operation | Zero unauthorized data, mutations, jobs, or files created |

Tokens and accounts must belong to controlled test environments. Never use real people's credentials as fixtures or paste them into reports.

### 10.3. Verifying actual effects

For denied requests, verify zero data left via responses, streams, headers, or files. For write operations, inspect database mutations, messages, jobs, and external calls that might have fired.

A controller can return `403` accurately yet still invoke the service before checking. Status alone is thus partial evidence. Tests must inspect business boundaries and target systems.

For races between permission changes and execution, define when decisions take effect, which operations started, and transaction bounds. Do not demand retracting already-sent bytes as if every byte were reversible, yet never use that as an excuse to skip controls on new operations.

### 10.4. Given–When–Then criteria

```gherkin
Scenario: Policy service outage creates no access from expired-condition cache
  Given a user with a verified authenticated identity
    And the endpoint requires an authorization decision for submission.read
    And the cache no longer satisfies defined usage conditions
    And the policy service is unavailable
  When the user sends a request to the protected resource
  Then the system does not perform the protected read operation
    And returns no data or metadata outside disclosure policy
    And the response reflects a control error per contract
    And audit does not falsely record that the token was definitely invalid
    And the client does not auto-refresh the session merely due to this technical error
```

Tests must run through real enforcement points in test environments rather than unit-testing a mapper returning `503`. If an approved local policy fallback exists, add dedicated tests proving its usage conditions and bounds.

### 10.5. Anti-inference verification and conclusion limits

For protected auth error groups, compare public attributes per policy. Do not demand identical random request IDs; separate valid variance from variance revealing sensitive states.

Timing checks require multiple samples, recorded configs, and load conditions. Never prove safety from one request or fixed sleeps. Timing tests also do not replace anti-automation limits and risk-based monitoring.

Reports must cite endpoints, credential mechanisms, principals, relationships, tenants, policy versions, cache configs, and executed error branches. Never generalize a single controller's working auth middleware to all paths.

## 11. Audit, monitoring, and operational changes

### 11.1. Recording accurately what is known

Audit example for an authorization denial after successful authentication:

```json
{
  "event": "access_control_decision",
  "principalState": "AUTHENTICATED",
  "actorRef": "teacher-test-a",
  "action": "submission.read",
  "resourceRef": "submission-test-42",
  "tenantRef": "tenant-test-a",
  "decision": "DENY",
  "reasonCode": "RELATION_NOT_ALLOWED",
  "policyVersion": "authz-policy-v4",
  "requestId": "req-test-013"
}
```

References still need protection as they link people to resources and activities. Never log access tokens, refresh tokens, session cookies, passwords, or full authorization headers.

When unauthenticated, `actorRef` must never pull self-asserted claims and label them verified. Minimal correlation details for abuse detection may be needed, with clear labeling of trust level, purpose, and access controls.

Never query out-of-scope resources solely to enrich log messages. If the system only knows "no resource in permitted scope," audits should reflect exactly that without extrapolating.

### 11.2. Distinguishing attack behavior from control outages

Rising invalid-token counts differ from rising connection failures to verifiers. Rising relationship denials differ from all principals getting denied after a policy deploy.

Monitoring should separate confirmed authn errors, authz DENYs, evaluation errors, stale-cache hits, revocation lag, and refresh loops. Labels use finite codes, omitting user IDs, tokens, or raw URLs.

Public messages may stay generic while operations get clear signals to spot technical failures. Never disable controls just to lower dashboard error counts.

### 11.3. Key, policy, and permission-model changes

Key rotation, IdP swaps, audience changes, added scopes, role edits, relationship changes, or cache configs can alter error behavior. Verify affected cases before relying on new states.

When new policies fail to load or are misconfigured, rollback plans must preserve control boundaries and locked revocation effectiveness. Never revert to stale grants or overly broad configs simply because they kept traffic flowing before.

After restores, permission tables may predate recent revocations. Reconcile authoritative sources, policy versions, and credential states before reopening protected flows.

### 11.4. Evidence and accountability

Identity owners govern credential acceptance criteria; data and business owners define permissions; service teams enforce controls; client teams handle responses; operations monitors and responds to incidents.

Splitting responsibilities never lets one layer assume another checked without a contract. Name decision origins, enforcement points, and evidence proving trusted context propagation.

## 12. Traceability from risks to evidence

| Risk | Related requirements | Architectural decision | Key evidence | Example owner |
|---|---|---|---|---|
| R-AA-01 | REQ-AA-02, REQ-AA-05 | Verification profiles and post-check principal creation | TC-AA-01, TC-AA-03 to TC-AA-05 | Identity team |
| R-AA-02, R-AA-03 | REQ-AA-03, REQ-AA-07 | Action, object, and tenant permissions with execution binding | TC-AA-06 to TC-AA-08, TC-AA-18 | Application team, data owners |
| R-AA-04 | REQ-AA-04 | Indeterminate outcomes deny; explicit conditional fallbacks | TC-AA-09, TC-AA-10 | Platform and security teams |
| R-AA-05 | REQ-AA-06 | Mechanism-aligned disclosure policy and responses | TC-AA-16, timing checks | Identity and privacy teams |
| R-AA-06 | REQ-AA-09 | Revocation bounds, invalidation, and post-restore reconciliation | TC-AA-11, TC-AA-12 | Authorization and operations teams |
| R-AA-07 | REQ-AA-08, REQ-AA-12 | Client error classification, bounded refresh, isolated upstream creds | TC-AA-14, TC-AA-15 | Client and integration teams |
| R-AA-08, R-AA-10 | REQ-AA-01, REQ-AA-11 | Enforcement inventory, internal context, explicit job authority | TC-AA-02, TC-AA-08, TC-AA-12, TC-AA-13 | Platform and application teams |
| R-AA-09 | REQ-AA-10 | Minimal audits separating verified identities from self-asserted claims | TC-AA-17 | Security and operations teams |

Whenever adding endpoints or changing authn/authz, update error catalogs, client behavior, and tests together. Accurate status with wrong effects, wrong knowledge disclosure, or broken remediation still fails requirements.

## 13. Applied exercise

A learning platform decodes JWTs and uses the `role` field to grant access. Tenant admins can read submissions of any organization. On policy service timeouts, the app uses an unbounded cache. All errors return `401`; clients refresh tokens in a loop. Logs capture raw Authorization headers and use `sub` of unverified tokens as actor. Export jobs run hours later using tokens stored in job payloads.

Produce a replacement specification:

1. Distinguish authn errors, authz DENYs, and indeterminate outcomes in each scenario.
2. Build a principal, action, object, and tenant matrix; mark where blocks must precede disclosure or effects.
3. Design mechanism-specific HTTP contracts including challenges, public codes, existence-hiding policy, and internal-only details.
4. Write at least six requirements with IDs, error conditions, owners, and acceptance criteria.
5. Define cache rules, revocation bounds, primary-outage fallbacks, and post-restore reconciliation.
6. Design client behavior for invalid tokens, missing rights, step-up auth, and service errors.
7. Write tests for spoofed claims, wrong tenant, object relationships, dependency outages, forged headers, and delayed jobs.
8. State remaining limitations, especially already-started operations, already-sent bytes, and decisions resting on caches within acceptable windows.

A complete design connects internal causes, control decisions, public responses, and business effects. Only when these parts are explicit and evidenced does authentication and authorization error handling become concrete, measurable, and verifiable across the system lifecycle.
