# Post-Remediation Verification of Services and Policies

## Purpose of Verification

After remediating a Keycloak incident, a system may have received a patch, corrected configuration, or new key set, yet still not be ready to serve users. An API may keep accepting old tokens; an application may retain local sessions; a client may pull wrong roles; or one tenant may access another tenant's data. Post-remediation verification must therefore prove two things simultaneously: services operate according to business needs, and security boundaries are genuinely enforced.

This lesson belongs to the incident-response scope of the centralized Keycloak identity management platform. Content spans realms, clients, users, roles, groups, OIDC/SAML, MFA, identity providers, and services consuming login outcomes. The approach applies to applications and APIs across languages, independent of any specific framework.

After this lesson, learners will be able to:

- Translate remediation measures into testable hypotheses.
- Build a test suite covering both permitted access and access that must be denied.
- Distinguish Keycloak health from resource-protection enforcement at applications.
- Inspect sessions, credentials, and tokens existing prior to remediation.
- Collect evidence and decide on partial recovery or halting recovery.

## 1. Distinguishing Recovery States

An incident does not end merely because the login page opens. Recovery can be viewed across four states:

| State | Question to Answer | Example Evidence |
| --- | --- | --- |
| Change applied | Which component was fixed, with what version/config? | Change ID, image digest, list of updated settings |
| Service deliverable | Are network paths and required dependencies working? | Readiness, discovery queries, synthetic login transactions |
| Policy effective | Do the right actors hold the right rights while invalid actors are denied? | API test results, MFA, redirect URIs, tenant isolation |
| Ready to reopen | Does the proven scope align with residual risk? | Decision record, monitoring thresholds, accountable owner |

The first three states feed the fourth. If business login succeeds while the original attack vector remains open, you cannot proceed to reopen service. If security boundaries hold while legitimate users cannot work, a recovery issue remains to solve.

Define two timestamps separately:

- `T_fix`: time the remediation measure takes effect on the relevant component.
- `T_verify`: time verification evidence completes for a specific recovery scope.

`T_fix` may differ across nodes, deployment regions, applications, and APIs. Do not treat the timestamp a configuration was edited in the admin UI as proof everywhere has received that configuration.

## 2. Starting from Incident Hypotheses and Impact Scope

Before testing, restate the incident as a concrete claim. Example:

> A compromised admin account added a user to a group mapped to a payment-approval role. Remediation removed the unauthorized membership, secured the admin account, revoked related sessions, and updated rejection of old tokens at the payment API.

That statement drives multiple distinct checks. Removing group membership only resolves current permission assignment; it does not prove already-issued tokens are rejected by the API. Rotating admin credentials also does not prove other service accounts were left untouched during intrusion.

Tabulate scope before running tests:

| Item | Details to Record |
| --- | --- |
| Realm/tenant | Affected realms, tenants, and related data boundaries |
| Client | Web, mobile apps, service accounts, SAML service providers |
| Identity | Compromised users, administrators, service accounts, test accounts |
| Permissions | Realm roles, client roles, composite roles, groups, mappers, delegated admin rights |
| Artifacts | SSO sessions, app sessions, access tokens, refresh tokens, offline tokens, secrets, certificates |
| Enforcement points | Keycloak, reverse proxies, API gateways, backends, external authorization systems |
| Dependencies | Databases, caches, external IdPs, LDAP, DNS, TLS, time sync |
| Deployment scope | Nodes, clusters, regions, and traffic paths needing representation |

Do not overlook realms and clients sharing an affected component. Conversely, do not claim system-wide verification when testing only one client in one realm.

### 2.1. Where Does the Reference Configuration Come From?

Compare against pre-incident approved configuration combined with desired post-remediation state. Backups are just one input: they may be stale, may contain the unauthorized edits themselves, or may lack necessary security fixes.

Focus comparison on high-impact fields:

- Enabled/disabled state of clients, protocols, and allowed flows.
- Redirect URIs, post-logout redirect URIs, web origins, and logout URLs.
- Client credentials, client authentication methods, and service account permissions.
- Roles, composite roles, group memberships, default roles, and delegated admin rights.
- Client scopes, protocol mappers, audiences, and identity claims emitted to applications.
- Authentication flows, MFA conditions, required actions, and account-recovery mechanisms.
- Identity providers, federation, and external account-linking rules.
- Session policies, token lifetimes, offline access, and signing keys.

When changing permissions, evaluate effective permissions too. A role removed directly from a user can still be granted via groups or composites. An unchanged mapper can emit different claims if input memberships were altered.

## 3. Designing Verification Gates Before Reopening Traffic

Work can be structured using ordered gates:

```mermaid
flowchart TD
    A[Lock scope and desired state] --> B[Verify service and dependencies]
    B --> C[Verify authentication and identity]
    C --> D[Verify pre-fix sessions, tokens, and credentials]
    D --> E[Verify permissions and tenant boundaries at resources]
    E --> F[Restore limited traffic]
    F --> G[Monitor over agreed window]
    G --> H[Approve next recovery scope]
    B --> X[Halt or revert to restricted state]
    C --> X
    D --> X
    E --> X
    G --> X
```

Arrows to the halt state trigger when defined failure criteria occur. Do not wait until the end of the test suite to surface a recovery-blocking failure.

Examples of blocking conditions:

- A token from tenant A reads objects belonging to tenant B.
- A disabled account still establishes a new session via an alternate login path.
- A credential identified as exposed still obtains new tokens.
- A regular user successfully invokes an administrative operation.
- The original exploit path remains reproducible in a safe test.
- An API group still accepts tokens from the set required to be invalidated by the incident plan.

Establish criteria upfront to avoid shifting the definition of success after seeing results. Error and latency thresholds must tie to system SLOs; do not apply one generic number to every deployment.

## 4. Verifying Services Through Real Access Paths

### 4.1. Process Health and Serviceability

Keycloak health endpoints serve distinct purposes. Liveness reflects process vitality; readiness reflects request-handling readiness. When health is enabled, these endpoints are typically exposed via the management interface on port `9000` under current defaults; exact locations must match the running version and topology. Reference [Keycloak health guide](https://www.keycloak.org/observability/health).

A passing readiness endpoint check does not prove that:

- External users can connect through DNS, TLS, load balancers, and reverse proxies.
- The exact realm returns metadata with the expected issuer.
- Legitimate clients can log in and APIs accept valid tokens.
- Resource-protection policies are actually enforced.

Test from at least two perspectives where applicable: internal operational network and user/application paths. Tests traversing proxies must preserve exact production hostnames and TLS contexts.

### 4.2. Discovery and Public Keys

The PowerShell example below inspects only a realm's public metadata over HTTPS. Substitute approved URLs and issuers; if a context path exists, the URL must include it.

```powershell
$expectedIssuer = 'https://sso.example.org/realms/customer'
$discoveryUri = "$expectedIssuer/.well-known/openid-configuration"

$metadata = Invoke-RestMethod -Uri $discoveryUri -Method Get -TimeoutSec 10
if ($metadata.issuer -cne $expectedIssuer) {
    throw 'Issuer does not match approved value.'
}

$jwksUri = [uri]$metadata.jwks_uri
if ($jwksUri.Scheme -ne 'https') {
    throw 'JWKS does not use HTTPS.'
}

# Proceed only if the JWKS URI is also in the system's trusted target list.
$approvedJwksUri = "$expectedIssuer/protocol/openid-connect/certs"
if ($jwksUri.AbsoluteUri -cne $approvedJwksUri) {
    throw 'JWKS target is not approved.'
}

$jwks = Invoke-RestMethod -Uri $jwksUri.AbsoluteUri -Method Get -TimeoutSec 10
if (@($jwks.keys).Count -eq 0) {
    throw 'JWKS contains no keys.'
}

[pscustomobject]@{
    Issuer = $metadata.issuer
    PublicKeyIds = (@($jwks.keys | ForEach-Object { $_.kid }) -join ',')
}
```

Keycloak publishes JWKs via the certificates endpoint; verifiers may cache keys. Publishing a new key does not prove all APIs updated their caches. Therefore, after signing-key incidents, test across representative verifier groups with warmed caches and post-refresh per design. See [Keycloak OIDC endpoints](https://www.keycloak.org/securing-apps/oidc-layers).

Do not treat decoding a JWT payload as verification. A tool parsing `iss`, `aud`, `exp`, or roles only proves the token is structurally parseable; it neither verifies signatures nor confirms recipients apply claims properly.

### 4.3. Cluster and Dependencies

In multi-node systems, run synthetic transactions through the load balancer and capture enough trace info to identify traversed components. When testing individual nodes, use designed internal paths; do not disable TLS checks or alter issuers just to make a test pass.

Observe:

- Nodes run identical approved versions, configs, and providers.
- Database connections and cluster health remain stable under representative load.
- DNS, TLS certificates, system clocks, and trust stores cause no intermittent errors.
- Node entry/exit follows readiness and draining mechanisms cleanly.
- New logins and refreshes behave properly when traffic shifts across nodes.

Fault tolerance should be verified in suitable environments or planned tests. An incident currently recovering is no excuse to arbitrarily shut down production nodes en masse.

### 4.4. Reverse Proxy and Administrative Surface

Verify generated URLs do not point to unexpected hostnames or wrong protocols. With TLS-terminating proxies, verify how proxies set/overwrite forwarding headers. Also attempt accessing administrative paths from unauthorized locations and verify rejection per design. Configuring a dedicated admin hostname does not substitute for network access restrictions. These requirements relate to Keycloak's [reverse proxy configuration](https://www.keycloak.org/server/reverseproxy.html) and [hostname configuration](https://www.keycloak.org/server/hostname).

## 5. Verifying Authentication and Identity

Use dedicated test identities with representative test data that avoids business impact. Do not bulk-log-in with real user accounts and do not capture passwords, OTPs, or tokens into incident records.

### 5.1. End-to-End OIDC Login

For applications using Authorization Code and PKCE, execute that exact flow via a browser or approved test harness. Do not substitute password grant simply because calling the token endpoint is easier to script; switching flows can bypass MFA, brokering, and browser flow conditions.

A successful transaction must prove:

1. Users land on the right realm and right client.
2. Valid redirect URIs succeed; unlisted destinations are rejected.
3. The application verifies transaction state, PKCE, and anti-tampering values per flow.
4. The identity received by the application matches the expected test account.
5. Tokens target the right recipient and the API actually processes valid requests.
6. No secrets or tokens appear in URLs, application logs, or test reports outside designed protocol mechanics.

When validating tokens, distinguish ID tokens for authentication from access tokens for APIs. Do not prove an API is safe by sending a valid ID token and merely observing it can be decoded.

### 5.2. MFA and Account Recovery

Test both new sessions and sessions existing prior to remediation. An MFA condition valid for new logins may not re-trigger inside an already-authenticated SSO session. If the goal is forcing re-authentication or step-up assurance, verify that exact mechanism on the involved applications.

Required test cases:

- Users in MFA-required groups perform new logins, complete valid factors, and reach allowed actions.
- The same user without completing MFA cannot reach high-assurance operations.
- Replaced or revoked old factors can no longer be used under corresponding flows.
- Forgot-password, recovery codes, and external IdP logins do not create a bypass violating remediation goals.
- Disabled accounts cannot create new sessions via local login or in-scope brokering/federation.

When verifying brute-force protection, use controlled attempts to confirm policy and unlock via procedure; never turn testing into widespread account lockouts.

### 5.3. External IdPs and SAML

If IdP linking exists, verify post-broker identities via stable identifiers and link relationships rather than displayed email addresses alone. Test cases that must not auto-link accounts and verify roles/attributes received from IdPs do not expand privileges beyond design.

For SAML, test per representative service provider: initiation mode in use, Entity ID, ACS destination, assertion recipient, lifetimes, signatures, and attribute mappings. If the incident involved a SAML signing certificate, prove the service provider uses the new trust configuration and rejects removed old artifacts. Do not infer SAML outcomes from a successful OIDC login.

## 6. Testing Artifacts Existing Prior to Remediation

This is frequently the largest gap in verification. Partition artifacts into two sets: pre-change and post-change. Pre-change test sets should be held in secure test storage only if authorized; never place real values into training docs or logs.

| Artifact | Question to Prove | Observation Point |
| --- | --- | --- |
| Compromised password/credential | Can it still create new sessions or tokens? | Corresponding auth flow |
| SSO session | Can revoked sessions continue or mint new SSO? | Browser with old cookies |
| App session | Do local session cookies still allow protected actions? | App and its backend |
| Old access tokens | Does the API accept or reject per remediation goal? | Each token-verifier type |
| Old refresh tokens | Can they obtain new tokens post-revocation? | Token endpoint via valid client |
| Offline tokens | Was offline capability revoked to the exact scope? | Offline sessions and actual usage flows |
| Old client secrets | Can service accounts keep obtaining tokens? | Client auth mechanism in use |
| SAML assertions/sessions | Does the SP retain sessions or trust old signatures? | Service provider |

### 6.1. Logout Does Not Mean Old Tokens Are Blocked at Every API

An API validating JWTs solely locally may keep accepting unexpired tokens unless it checks supplementary revocation state. Identify the enforcement mechanism used: short lifetimes, introspection, blocklists, server-side sessions, or custom integrated controls. Do not treat Keycloak logout as proof of instant revocation for all client types.

Likewise, applications may retain independent sessions after SSO. Back-channel logout must be verified at the receiving application; observing successful dispatch from Keycloak does not prove app cookies lost validity. [Keycloak administration documentation](https://www.keycloak.org/docs/latest/server_admin/) describes logout and offline session mechanisms; integrated application behavior still requires direct testing.

Put offline access in a separate test group. Never infer offline token revocation effectiveness solely from browser session termination.

### 6.2. Signing Keys and Client Credentials

After rotating signing keys, verify new tokens use the approved key and are accepted by APIs. For keys identified as exposed, prove trusting parties stop accepting tokens signed with that key per the handling plan, even when old caches exist. Routine key rotation and compromised-key handling have different urgency rules; never prolong trust in a compromised key merely to avoid disruption. See key management in the [Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/).

For client secrets, acceptance of old secrets depends on the chosen transition policy. If the incident goal is immediately invalidating an exposed secret, an overlap window allowing both secrets means that goal is unmet. Record the transition expiration timestamp and re-test afterward instead of only testing that the new secret works.

### 6.3. Do Not Substitute an Introspection Result for Resource Testing

Introspection reports token state at its endpoint and requires an authorized client. It helps when that is the validation mechanism the API actually uses. However, a Keycloak response does not prove the API checks audiences properly, applies roles properly, or rejects tokens at runtime. Final decisions must be observed at the protected resource. See [Keycloak introspection description](https://www.keycloak.org/securing-apps/oidc-layers).

## 7. Verifying Policies at the Final Decision Point

A security policy has at least three links:

```text
Permission grant source -> emitted/looked-up info -> enforcement point on resource
```

Example: group membership grants a client role; tokens carry that role; API checks the role and relationship to the data object. Checking one link alone does not prove the full chain holds.

### 7.1. Allow and Deny Test Matrix

Suppose a system has tenants `north` and `south`, client `invoice-web`, and an invoice API. In tenant `north`, `viewer` may read and `approver` may approve; nobody may access another tenant's invoices simply by knowing an ID.

| ID | Identity/Artifact | Resource or Action | Expected Outcome |
| --- | --- | --- | --- |
| P01 | Valid north viewer | View north invoice | Succeeds with exact test data contents |
| P02 | Valid north approver | Approve test north invoice | Succeeds on controlled test object |
| N01 | Valid north viewer | Approve north invoice | Denied; invoice state unchanged |
| N02 | North viewer | View south invoice | Denied per API contract; no data leaked |
| N03 | Validly signed token, wrong audience | Call invoice API | Denied |
| N04 | No token | Call protected endpoint | Denied |
| N05 | Expired test account token | Call protected endpoint | Denied |
| N06 | User whose permissions were removed | Obtain new token then approve | Denied |
| N07 | Pre-removal token | Approve test invoice | Per defined revocation goal; failing to block fails if immediate revocation required |
| N08 | Token from realm untrusted by API | Call invoice API | Denied |
| N09 | Regular user | Call admin action | Denied |
| N10 | Disabled credential | Request new token | Denied |

HTTP `401` usually corresponds to missing/invalid authentication, while `403` corresponds to insufficient permissions. Some APIs deliberately return `404` to hide resource existence. Test suites must match the concrete contract; never accept any non-`200` code as success since `500` may indicate a crash rather than proper policy enforcement.

For write operations, verify post-request state too. Returning an error response while committing the transaction anyway is a security failure. For sensitive data, inspect returned bodies and metadata using safe test tools; checking status alone misses error responses leaking protected content.

### 7.2. Tenants Are a Boundary That Must Be Tested with Data

In multi-realm models, test tokens from another realm against the protected API. In shared-realm models, test identities from another tenant, swap object IDs in path/query/body, and alter tenant contexts a client might send.

Critical checks:

- Never rely solely on caller-declared tenant parameters.
- Never allow an identically named role in another tenant to confer out-of-scope rights.
- Never overlook list, search, file-download, export, or background-job endpoints.
- Never confuse hiding UI buttons with server-side authorization controls.
- Never let permission caches or shared data caches use wrong tenant keys.

This is a system-wide check. Keycloak supports identities and roles, yet relationships between users and business records are frequently enforced at APIs or data stores.

### 7.3. If Using Keycloak Authorization Services

Evaluate resources, scopes, policies, permissions, and identities under the remediated policy. Policy evaluation helps verify decisions inside Keycloak; afterward, call the real API with corresponding tokens/permissions to prove the enforcement point actually honors that decision. Reference [Evaluating and testing policies in Authorization Services](https://www.keycloak.org/docs/latest/authorization_services/).

If the system does not use Authorization Services, do not introduce this layer just to finish verification. Test where the system currently enforces authorization—such as gateways, backends, or external policy engines.

## 8. Measuring Propagation Latency and Checking Cache State

After a change, ask not only what the final outcome is, but also how long it takes to take effect across all critical points.

One measurement approach:

1. Record when the change is confirmed at the authoritative admin source.
2. From representative test points, send requests with test identities/artifacts on an agreed cadence.
3. Record when each point starts returning the expected outcome.
4. Continue observing to catch oscillations or divergence across nodes.
5. Compare timings against the incident's remediation bounds.

Effective latency of enforcement point `i` can be expressed as:

```text
EffectiveLatency(i) = TimeOfAccurateDenial(i) - TimeOfSourceChange
```

This formula is useful only when clocks are synchronized and timestamp semantics are clear. If tests run every 30 seconds, measurements have sampling-interval uncertainty; never report millisecond precision.

Test both populated caches and freshly initialized caches. Restarting one API so a test passes proves only post-restart state; it can mask un-restarted instances still trusting old keys or privileges. If restarts are mandatory, track completion across the full instance list.

## 9. Collecting Correlatable Evidence

Evidence should connect changes, test cases, and enforcement results. A minimal record can look like:

```yaml
incidentId: INC-EXAMPLE-204
verificationId: VERIFY-17
testCase: N02
executedAt: 2026-11-30T07:30:00Z
environment: production-canary
realm: customer
client: invoice-web
identityAlias: test-north-viewer
artifactClass: post-fix-access-token
resourceAlias: invoice-south-fixture
expectedDecision: DENY
observedDecision: DENY
expectedHttpStatus: 404
observedHttpStatus: 404
businessStateUnchanged: true
requestId: verify-17-n02
configurationChange: CHANGE-782
result: PASS
```

This is an evidence-structure template, not a Keycloak configuration. In practice, use IDs and fields supported by your observability stack; do not assume a request ID header is logged automatically across every tier.

Never store passwords, OTPs, client secrets, session cookies, assertions, or full tokens in this record. Use aliases or artifact IDs managed in a controlled evidence store. Personal data in logs must be minimized per verification purpose and organizational retention policy.

To mark a test case passed, you should be able to link:

- Request from the test tool.
- Related login or admin-change event, if applicable.
- Authentication/authorization decision at the enforcement point.
- Business data state post-request.

Absence of error logs is not proof an attack path is blocked. Perhaps no traffic hit it, logging was off, or an unobserved path handled it.

## 10. Phased Reopening and Conditional Monitoring with Stop Criteria

Once mandatory cases pass, reopen a narrow slice—such as a test user group or low-risk client group. Canaries must traverse representative components; routing them through a special path prevents results from representing the whole system.

Minimum monitoring:

| Signal | What to Analyze |
| --- | --- |
| Login success rate | Are legitimate users recovering? |
| Token/refresh errors by client | Are there wrong secrets, issuers, keys, session lifetimes, or clock skew? |
| MFA rejection rate | Is policy working or are users unable to complete flows? |
| API 401/403 and DENY decisions | Expected blocks or a wide-impact misconfiguration? |
| Anomalous admin actions | Are unapproved changes continuing to appear? |
| Latency and dependency errors | Did remediation degrade service capacity? |
| Tenant boundary violations | Even a single confirmed case can halt scope expansion |

A rise in `403` responses after narrowing permissions may signal working policy or accidental blocking of legitimate workflows. Break down by client, test identity, and operation; aggregate request counts alone obscure the difference.

Monitoring windows must span relevant cycles such as refreshes, re-logins, node shifts, and cache expirations. Never assume ten quiet minutes covers tokens or caches lasting several hours. When unable to wait a full cycle during initial reopening, document what remains unproven and retain corresponding scope limits.

### 10.1. How to Halt and Roll Back?

Upon detecting a critical failure, return the affected scope to a predefined state: pause clients, restrict endpoints, throttle traffic, or isolate components. Select actions aligned with the incident plan and available permissions.

Service-recovery rollbacks must never automatically restore exposed credentials, suspected compromised keys, or erroneous over-permissive policies. Distinguish rolling back an application release from undoing a preventive containment control. Every proposed reversal must be re-evaluated against incident-elimination goals.

## 11. Practice Scenario: Permissions Removed Yet API Still Permits

### Context

In the `customer` realm, test account `north-viewer` was mistakenly added to group `finance-approvers`. The invoice API validates JWTs locally and caches public keys. After removing the group membership and terminating SSO sessions, operations verified fresh logins no longer carry the invoice-approval role.

Stopping here leaves verification incomplete. Tokens issued prior to remediation may still contain the old role and remain unexpired. Application sessions may also remain active.

### Required Test Suite

| Step | Test | Key Takeaway |
| --- | --- | --- |
| 1 | Fresh login, view test north invoice | Legitimate viewing still works |
| 2 | New token calls test invoice approval | New permissions no longer permit approval |
| 3 | Old token calls approval action | Directly assesses risk of already-issued privileges |
| 4 | Refresh token from revoked session requests new token | Verifies revocation on token issuance path |
| 5 | Old app cookie accesses approval task | Verifies application's local session |
| 6 | North identity accesses test south invoice | Verifies tenant boundary remains intact |
| 7 | Repeat across API instance groups | Detects inconsistent configs or caches |

### Interpreting Results

Suppose step 2 passes while step 3 still approves. The right conclusion is that new permission issuance is fixed, while invalidating old privileges at the API remains unmet. Do not conclude Keycloak failed to remove the role; the old token reflects state at issuance time and the API decides based on that token.

If the incident plan demands immediately blocking all wrongly granted approval rights, apply a system-supported blocking control at the enforcement point and re-test across all relevant API groups. If an organization accepts a bounded remaining window in another situation, that acceptance decision must document scope, deadline, and accompanying compensating controls. Never assume risk acceptance simply because a token expires soon.

If only one node still permits access, prioritize checking deployment consistency and cache state on that node. If every node permits access, revisit revocation design and API decision logic.

## 12. Verification Completion Criteria

A verification package sufficient for decision-making should include:

- Locked scope of realms, clients, tenants, enforcement points, and config versions.
- Traceability from each remediation action to corresponding test cases.
- Results for both allow and deny transactions, including the original attack path in safe test form.
- Results for both old and new artifacts, explicitly stating session/token/cache limits.
- Evidence from business resources, not solely from Admin Console or token payloads.
- Status of representative nodes/applications and portions that could not be tested.
- Post-reopening monitoring results, stop criteria, and decision owner.

A concise decision table can be used:

| Evidence Status | Appropriate Decision |
| --- | --- |
| Functionality and policies pass, stable observation within defined scope | Reopen approved scope |
| One client group passes, another unverified | Reopen only passing group if operational boundaries allow |
| Widespread login failures without over-privilege indicators | Keep restrictions and continue recovery work |
| Over-privilege, cross-tenant access, or exposed credential valid against goals | Halt expansion, continue containment and remediation |
| Missing evidence on critical risk path | Keep that portion marked unverified |

Outcomes must be stated concretely, for example: “Verified OIDC logins and invoice API permissions for both tenants across instance groups A/B; batch client offline access has not yet reopened pending revocation testing.” This wording shows operators exactly what is proven and what still requires action.
