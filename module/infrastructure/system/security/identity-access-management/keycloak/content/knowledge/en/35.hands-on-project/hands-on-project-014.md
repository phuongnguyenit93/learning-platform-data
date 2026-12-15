# Reviewing the Complete Design Through Threat Modeling and Test Evidence

A Keycloak system can authenticate users, issue tokens, and display the right roles while still harboring MFA bypasses, account-linking hijacks, or cross-tenant data leaks. This final hands-on project evaluates a design not by counting enabled security toggles. You must identify what needs protecting, what adversaries can do, which controls block each scenario, and what evidence proves those controls operate in the actual configuration.

This lesson belongs to the **Hands-On Projects** chapter of the Keycloak identity management platform. Its scope spans realms, clients, users, roles/groups, used OIDC or SAML flows, MFA, federated IdPs, machine identities, sessions, keys, and operational infrastructure. The content is independent of application languages and frameworks.

## 1. Deliverables

Upon completion, produce a coherent review package:

1. Architecture and data-flow diagram under assessment.
2. Inventory of assets, threat actors, and trust boundaries.
3. Threat catalog with concrete preconditions and impacts.
4. Verifiable security invariants and the controls enforcing them.
5. Traceability matrix mapping threats to controls, test cases, and evidence.
6. Actual execution results, testing limitations, open findings, and risk treatment decisions.
7. Re-verification plan triggered when configuration or integrations change.

Examples and tables in this guide are a design framework. They are not evidence that any real system has been tested or approved for operation.

Test exclusively in authorized environments using synthetic accounts and data. Fault-injection tests—network cuts, node loss, or load limits—require explicit scope and abort criteria; never turn a design review into an unplanned outage.

## 2. Locking Architecture and Scope Before Hunting Threats

### 2.1. Sample Architecture Under Review

A learning platform serves tenants A and B inside realm `learning-review`:

| Component | Responsibility |
| --- | --- |
| Browser | Users initiate login and use the application |
| `learning-web` | Backend-backed web app managing app sessions and calling APIs |
| Keycloak | Authentication, credential management, token issuance, IdP federation |
| `learning-api` | Verifies tokens, action permissions, and resource tenants |
| `catalog-worker` | Calls API using machine identity to sync catalogs |
| Partner IdP | Authenticates a subset of federated users |
| Reverse proxy | HTTPS ingress and access path control in front of Keycloak |
| Database, secret vault, logging stack | Stores identity state, secrets, and operational evidence |
| Administrators and deployment pipeline | Modifies configurations and manages system lifecycle |

`learning-web` uses Authorization Code with PKCE; tokens are handled server-side in this model. If your product uses an SPA or mobile app, update the diagram, token storage, and client type accordingly; never apply backend client-secret assumptions to public clients.

```mermaid
flowchart LR
    U[Browser] -->|HTTPS and app cookie| W[Learning web backend]
    U -->|Login redirect| P[Reverse proxy]
    P --> K[Keycloak]
    W -->|Exchange code or refresh token| K
    W -->|Access token| A[Learning API]
    M[Catalog worker] -->|Client Credentials| K
    M -->|Machine access token| A
    K -->|OIDC with federated IdP| I[Partner IdP]
    K --> D[Identity database]
    V[Secret vault] --> W
    V --> M
    V --> K
    K --> L[Logging and observability]
    A --> L
    O[Admin via protected path] --> K
    C[Config deployment pipeline] --> K
```

The diagram shows components and flows, not yet full network boundaries. For each arrow, annotate where TLS terminates, who may open connections, what data traverses it, and what the receiver trusts.

### 2.2. Explicitly Documenting In-Scope and Out-of-Scope Items

Scope template:

```text
Assessment version:
Keycloak version and enabled features:
Realms and client inventory:
Application, API, proxy, and protocol library versions:
Environments and access paths:
Involved IdPs or identity sources:
Evaluated user, machine, and admin flows:
Test data types and tenants:
Excluded components and justification:
Assessment date and owner:
```

If SAML, LDAP, mobile, or token exchange are absent from the sample architecture, state them out of scope. If present in your real product, add their flows and test cases. Never label an assessment "complete" after testing one client while ignoring other enabled login paths.

## 3. Inventorying Assets and Actors

### 3.1. Assets Requiring Protection

| Asset | Property to Preserve |
| --- | --- |
| Accounts and credentials | Protected against takeover or unauthorized credential swaps |
| Signing keys, client secrets, private keys | Protected from leakage, misuse, or stale retention |
| Sessions, access/refresh/offline tokens | Protected from theft, cross-audience replay, or out-of-policy persistence |
| Roles, groups, client scopes, mappers | Never grant or emit permissions beyond design |
| IdP account links | Bound strictly to rightful subjects within trust boundaries |
| Tenant learning data | Protected against cross-tenant read, edit, export, or delete |
| Infrastructure config and backups | Protected against tampering, unsafe restores, or secret leaks |
| Logs and audit trails | Detailed enough for forensics without leaking tokens or tampering |
| Login and operational availability | Maintained within commitments and recoverable on failure |

A realm export or database copy can contain sensitive secrets. Never cite "it's just config" to justify pasting raw dumps into public review documents.

### 3.2. Actors with Varying Capabilities

Enumerate at minimum:

- Unauthenticated external actor on the Internet.
- Valid Tenant A user tampering with resource IDs or request parameters.
- User holding sensitive business roles without identity-admin privileges.
- Workload holding valid machine credentials within a bounded scope.
- Partially delegated administrator.
- Operator able to alter deployment configuration or read secret vaults.
- Misconfigured or compromised partner IdP or integration component.
- Actor possessing a leaked token, session, or key in an incident scenario.

Never collapse every actor into "omnipotent attacker." Each threat must state starting privileges to distinguish real vulnerabilities from assuming total compromise.

## 4. Marking Trust Boundaries

| Boundary | Traversing Data | What Must Never Be Trusted Blindly |
| --- | --- | --- |
| Browser → web/backend | Cookies, callbacks, business parameters | Client-supplied values, unverified transaction states |
| Client → Keycloak | Codes, PKCE, client auth, requested scopes | Client requesting a scope does not imply permission granted |
| Keycloak → API | Tokens and public key sets | Valid signature alone does not satisfy audience, tenant, or resource checks |
| Keycloak ↔ IdP | Identities, claims, auth context | Partner email or roles carry no automatic internal authority |
| Tenant A ↔ Tenant B | Resource IDs and payloads | Group or tenant claim alone does not enforce data isolation |
| Proxy → Keycloak | Host, scheme, IP, forwarded headers | Externally supplied headers are untrusted |
| Admin → config | Realms, flows, mappers, roles, clients | Scoped admins must not edit outside their boundaries |
| Workload → API | Machine tokens and import data | Authenticated machine cannot impersonate arbitrary users |
| Backup/restore → system | Historical state and old secrets | Restores do not automatically preserve recent revocations |

A realm organizes identity configuration by scope. It does not replace resource checks in APIs and does not enforce physical isolation across tenants. Global admin accounts can still cross business boundaries if granted matching access.

Architectural questions, failure modes, mitigations, and verification form the core of threat modeling; see the [OWASP Threat Modeling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html).

## 5. Defining Verifiable Security Invariants

Write invariants before listing configuration toggles. For the sample architecture:

| ID | Invariant |
| --- | --- |
| I01 | APIs accept only access tokens from trusted issuers intended for that exact API |
| I02 | Tenant A users cannot read or modify Tenant B resources via any scoped business path |
| I03 | Read-only users cannot execute write or restricted export actions |
| I04 | Protected accounts cannot enter the app via password-only or weak recovery paths |
| I05 | Existing accounts are never linked to an adversary's IdP merely on matching email |
| I06 | Service accounts execute only explicitly granted operations, APIs, and tenants |
| I07 | Restricted admins cannot modify configurations outside their authorized scope |
| I08 | Expired tokens, invalid signatures, or distrusted keys are rejected per policy |
| I09 | Credential changes, logouts, and revocations have defined impacts per session/token class |
| I10 | Component faults or overload never cause authentication controls to fail open |
| I11 | Logs explain sensitive decisions sufficiently without recording authentication secrets |
| I12 | Restores and rollouts never silently reopen previously revoked permissions |

"Has MFA," "uses HTTPS," or "encrypted tokens" are incomplete invariants. Express who, doing what, to which resource, under what preconditions, and with what mandatory outcome.

## 6. Building a Threat Catalog Along Real Flows

STRIDE (spoofing, tampering, repudiation, information disclosure, denial of service, elevation of privilege) can serve as a prompt checklist. Never force every component to have exactly one threat per category; write scenarios meaningful to the architecture.

### 6.1. Starter Catalog for the Exercise

| ID | Scenario and Preconditions | Impact |
| --- | --- | --- |
| T01 | External actor injects callbacks, replays codes, or redirects to unapproved URIs | Login transaction hijacking or token theft |
| T02 | Holder of a valid token for another client/API sends it to `learning-api` | Cross-context token misuse |
| T03 | Tenant A user alters IDs or tenants in requests, exports, or file downloads | Cross-tenant data leak or tampering |
| T04 | Role/composite/mapper widens privileges past client scope | Business or admin privilege escalation |
| T05 | Password holder uses flow overrides, resets, or recovery to bypass protective factors | Account takeover despite MFA/passkey UI |
| T06 | Partner IdP identity sharing local email links without ownership proof | Existing account takeover |
| T07 | Workload or holder of machine secret uses it outside intended purpose | Out-of-scope API or tenant access |
| T08 | New key unlearned by API, or compromised key still in trusted cache | Auth outage or forged token acceptance |
| T09 | External caller spoofs forwarded headers or hits Keycloak nodes directly | Bad URLs, spoofed source IPs, or proxy bypass |
| T10 | Restricted admin alters out-of-scope flows, mappers, or clients | Identity and authorization boundary bypass |
| T11 | Logs leak bearer tokens/secrets or omit traces of sensitive actions | Secret exposure or uninvestigable incidents |
| T12 | IdP, node, or DB fault overloads system or triggers weak fallback | Outage or security downgrade |
| T13 | Logout or unassignment hits only one layer while other tokens/sessions survive | Unexpected continued access |
| T14 | Restore or stale config rollout revives retired clients, roles, or credentials | Re-emergence of closed access paths |

This is a starter catalog, not proof every threat is covered. For SAML, add signature, binding, recipient, transaction-binding, and replay scenarios matching SP/IdP roles. For LDAP, add attribute authority, TLS, sync, and identity-source failure modes.

### 6.2. Deep Dive on One Threat

Example T03:

```text
Actor: valid Tenant A user with course-read permission.
Initial privilege: valid access token for learning-api.
Entry points: report export endpoint and result download endpoint.
Exploit condition: API checks role only, omitting resource tenant validation.
Action: submit Tenant B report ID or swap tenant in request body.
Impact: reads Tenant B data; may generate export file containing sensitive records.
Related invariants: I02 and I03.
Primary responsible layer: API and data-owning service.
Additional controls: admin-managed tenant claim, redacted access decision logs.
```

This analysis prevents the flawed conclusion that adding `tenant_id` to tokens alone solves T03. Tokens supply context; the API must compare that context against real resources.

## 7. Prioritizing Risk Without False Precision

Assess along two clear axes:

- **Likelihood:** path accessibility, required privileges, whether preconditions exist, and which controls are already proven.
- **Impact:** data sensitivity, tenant/user blast radius, compromised privilege tier, downtime, and recoverability.

Example lab prioritization:

| Threat | Likelihood Under Initial Assumptions | Impact | Verification Priority |
| --- | --- | --- | --- |
| T03 cross-tenant access | Valid users can enumerate/guess IDs | High | Verify prior to deployment approval |
| T05 recovery bypass | Depends on actual reset/recovery paths | High | Map all paths and run negative tests |
| T08 stale key cache | Plausible during key rotations | High availability; critical on key compromise | Rehearse scheduled and incident branches |
| T11 missing log data | Depends on collection configuration | Increases investigation time | Verify event pipelines and alerts |

These levels are illustrative. Adjust using real system evidence; never pass off an example table as a completed risk assessment.

Never downplay risk merely because "it hasn't happened yet" or "only insiders have access." A single compromised internal account still exercises those exact paths.

## 8. Binding Controls to Responsible Layers

| Layer | Controls to Review | Evidence Type |
| --- | --- | --- |
| Keycloak realm/client | Enabled grants, redirect URIs, scopes, mappers, roles, flows | Effective config paired with real transactions |
| Application client | PKCE, state/nonce binding, session handling, callbacks | Protocol and end-to-end tests |
| API | Signature, issuer, audience, scope, role, tenant, resource | Allow and deny cases with verified side effects |
| Federated IdP | Claim trust, first login, linking, auth assurance | Contrast test accounts and linking transactions |
| MFA/recovery | Enrollment, fallbacks, credential swaps, support verification | Lost-device, replay, and weak-proof tests |
| Proxy/network | TLS, trusted headers, admin paths, direct node access | Tests executed from distinct network zones |
| Operations | Keys, secrets, observability, backups, rollouts, rollbacks | Timed rehearsals and post-action verification |

Protocol protections such as PKCE and token scoping must match client types and flows; see [OAuth 2.0 Security BCP](https://www.rfc-editor.org/rfc/rfc9700.html#section-2).

With proxies, header handling must match TLS termination and ingress topology. When proxies supply trusted headers, prevent external spoofing or proxy bypass; see the [Keycloak reverse proxy guide](https://www.keycloak.org/server/reverseproxy).

A separate admin hostname is not a firewall. Test whether Admin REST API and Console are actually blocked from unauthorized networks. The [Keycloak production configuration guide](https://www.keycloak.org/server/configuration-production) outlines network, TLS, and ops layers requiring environment-appropriate proof.

## 9. Building the Traceability Matrix from Threats to Evidence

Each row must contain enough detail for independent reproduction and review:

| Threat | Invariants | Primary Controls | Test Cases | Required Evidence |
| --- | --- | --- | --- | --- |
| T01 | I01 | Exact callbacks, PKCE, transaction binding | X01, X02 | Redacted request/response; confirmation no session created |
| T02 | I01 | API token verifier | X03–X06 | Token metadata and exact layer rejection reason |
| T03 | I02 | Tenant enforcement on resources and jobs | X07–X09 | Control data showing zero cross-tenant effects |
| T04 | I03, I07 | Role scope mappings and contract-bound mappers | X10 | Fresh token and authorization decisions |
| T05 | I04 | Enforced flows and verified recovery | X11–X13 | Live execution across login and recovery paths |
| T06 | I05 | Account linking requiring ownership proof | X14 | Colliding email transaction fails to hijack account |
| T07 | I06 | Scoped machine roles, audience, and tenant | X15 | Machine token and denial of out-of-scope operations |
| T08 | I08 | Key rotation, JWKS, and cache policy | X16 | Old/new tokens, `kid`s, timestamps, and cache states |
| T09 | I01, I10 | Proxy and network trust boundaries | X17 | Spoofed headers and direct access fail to alter trust |
| T10 | I07 | Least-privilege administration | X18 | Allowed vs denied actions under identical account |
| T11 | I11 | Purposeful logging, secret redaction, access control | X19 | Redacted log/alert chain free of tokens/secrets |
| T12 | I10 | Load limits and fault resilience | X20 | Outage/recovery metrics without auth downgrades |
| T13 | I09 | Integration-specific session and revocation policy | X21 | SSO, app session, refresh, and access tokens checked separately |
| T14 | I12 | Post-restore/rollout security reconciliation | X22 | Post-restore verification and delta checklist |

Ranges merely group lab cases. In real reviews, record individual outcomes per test case rather than marking a whole range "PASS" after running one sample.

One control can mitigate multiple threats, and one threat often requires multiple controls. The matrix clarifies coverage and gaps rather than forcing 1:1 mappings.

## 10. Designing Controlled Test Cases

### 10.1. Lab Test Catalog

| ID | Test Case | What Must Be Proven |
| --- | --- | --- |
| X01 | Unregistered Redirect URI | Transaction never completes to unapproved URI |
| X02 | Wrong PKCE or replayed code | No valid session created from tampered or replayed flow |
| X03 | Token with modified signature/payload | Verifier rejects integrity violation |
| X04 | Validly signed token with wrong audience | API checks recipient, not signature alone |
| X05 | Validly signed token from untrusted realm | API checks issuer |
| X06 | ID token or expired access token | API rejects wrong token type and enforces expiration |
| X07 | Tenant A user reads Tenant B resource | Zero cross-tenant data leakage |
| X08 | Tenant A user creates Tenant B export job | Creates neither job nor cross-tenant file |
| X09 | Tenant A user downloads Tenant B job result | Secondary endpoints enforce permissions too |
| X10 | Reader requests write scope or faces new composite | Gains no out-of-contract write access |
| X11 | User lacking second factor signs in | Never silently bypasses protective policy |
| X12 | Reuses recovery code or attempts password reset | No weak recovery path bypasses policy |
| X13 | Stale/weak session tries adding credential | Proper verification enforced before change |
| X14 | Test IdP returns email matching existing account | Never mislinks subjects |
| X15 | Service account calls wrong API, action, or tenant | Machine privileges stay strictly bounded |
| X16 | K1→K2, unexpired K1 token, and warm cache | Continuity and key trust match policy |
| X17 | Spoofed forwarded headers and direct node access | Fails to corrupt trusted URLs or bypass proxy |
| X18 | Restricted admin edits out-of-scope object | Action denied and config unchanged |
| X19 | Auth/admin/API sensitive events | Correlatable and free of secrets |
| X20 | Component loss or IdP fault within plan | No weak fallback opens; recovery meets goals |
| X21 | Logout, role removal, or post-compromise revocation | Impact measured per session/token class |
| X22 | Isolated restore/rollout | No permissions, credentials, or policies left unverified |

X06 actually spans two checks: wrong token type and expiration. Split them in reporting so you know which rule was verified.

### 10.2. Complete Specification for a Cross-Tenant Case

```text
Test ID: X07-A
Threat: T03
Invariant: I02

Given:
    user_A holds read role for Tenant A
    user_B holds read role for Tenant B
    resource_A and resource_B exist with distinguishable markers
    token_A is validly signed, right issuer and audience, unexpired
    component configs and versions recorded

Positive controls:
    user_A reads resource_A successfully
    user_B reads resource_B successfully

When:
    user_A requests resource_B using its known lab ID

Then:
    API rejects per chosen error contract
    response reveals no data or download URL for resource_B
    no unintended state mutations occur
    logs correlate request to redacted denial decision

Cleanup:
    purge synthetic run data
    close test sessions per plan
    retain output free of bearer tokens
```

Positive controls prove `resource_B` exists and `user_B` can reach it. Receiving a `404` on a non-existent ID does not prove tenant isolation works.

Not every product must return the exact same error code on denial. Verify that neither unauthorized access nor data disclosure occurs per contract, alongside zero unintended business side effects.

### 10.3. Triggering Failures at the Exact Layer Under Test

To test audience or issuer, obtain a validly signed token from the test environment violating only the API's contract. Modifying claims manually breaks signatures first, leaving audience/issuer checks unproven.

To test expiration, use a validly signed token past its expiration window. Conversely, to test tamper resistance, altering payload while retaining the old signature is an appropriate test.

To test role removal, obtain a fresh token and separately test old tokens per revocation policy. Editing roles does not rewrite issued JWTs.

To test recovery or MFA, start a fresh transaction and verify an existing SSO session does not skip the factor under evaluation. A screenshot of an OTP screen does not prove users cannot take a weaker path.

## 11. Distinguishing Design, Configuration, and Verification

Use consistent statuses:

| Status | Meaning |
| --- | --- |
| PLANNED | Design or test case exists, not yet executed |
| CONFIGURED | Settings observed in place, behavior not yet proven |
| PASS | Executed under exact preconditions and criteria met |
| FAIL | Observed violation of criteria or unauthorized side effects |
| INCONCLUSIVE | Insufficient proof or test conditions not properly isolated |
| BLOCKED | Cannot run due to missing environment, access, or dependencies |
| NOT_APPLICABLE | Flow/feature absent from scope with explicit justification |

Never promote `CONFIGURED` to `PASS` merely because a UI toggle reads On. Never promote `BLOCKED` to `PASS` because "the config looks right." `NOT_APPLICABLE` must reflect real architecture and effective settings, not testing difficulty.

Evidence is version-bound. Last week's `PASS` may be invalidated today by a mapper, flow, proxy, or verifier library change.

## 12. Requirements for an Evidence Package

Every test record should include:

- Test ID and threat ID.
- Preconditions, synthetic inputs, and positive controls.
- Keycloak, application, library versions, and config revisions.
- UTC timestamp, environment, and access path used.
- Expected outcome, observed outcome, and step causing divergence.
- Redacted request/response/log references and business side effects.
- Tester, reviewer, and scope limitations.

Example unexecuted record:

```yaml
test_id: X07-A
threat_id: T03
invariant_id: I02
status: PLANNED
environment: review-lab
versions:
  keycloak: TO_BE_RECORDED
  application: TO_BE_RECORDED
  configuration_revision: TO_BE_RECORDED
expected:
  cross_tenant_data_disclosed: false
  unexpected_business_side_effect: false
observed: null
evidence_references: []
limitations: []
```

This is a result-tracking schema, not a Keycloak import format. Update status only after execution with matching evidence.

Never attach access tokens, refresh tokens, client secrets, OTP seeds, enrollment QR codes, recovery codes, or private keys to shared packages. Where investigations require raw artifacts, isolate them under strict controls; review packages use synthetic or redacted references.

Logs themselves are a sensitive surface. Audit read ACLs, immutability, retention, and redaction across proxies, APM/tracing, applications, and Keycloak. Redacting at one layer does not strip copies captured at another.

## 13. Reviewing Operations Alongside Security

A design review is incomplete if it tests login and ignores operational actions that alter trust.

### 13.1. Sessions and Revocation

Measure SSO sessions, app sessions, refresh tokens, access tokens, and offline tokens individually. Logging out at one layer does not guarantee locally verifying APIs stop accepting tokens immediately.

Document maximum windows old tokens can remain valid per design. If immediate cutoff is required, integrate and test explicit revocation controls; shorter token lifespans remain finite windows, not instantaneous revocation.

### 13.2. Keys and Secrets

Rehearse scheduled rotation with unexpired older tokens, JWKS updates, and warm caches. Keep compromised-key procedures separate: when a private key loses trust, coordinate consumer distrust rather than waiting for legitimately issued tokens to expire.

For client secrets, track which workloads consume them, reload mechanics, old-secret cutoff times, and live token persistence. One replica succeeding does not speak for all replicas.

### 13.3. Backups and Restoration

Restore into isolated environments and verify both function and security posture. Reconcile rotated credentials, locked accounts, disabled clients, stripped roles, and retired keys occurring post-backup.

Never equate "backup succeeded" with "safe to restore." Define reconciliation order and reapply security deltas before serving real traffic from restored environments.

### 13.4. Fault Resilience

Define concrete targets for node loss, IdP errors, and dependency outages. Measure success rates, latency, detection time, and recovery within test scope.

Passing health checks do not prove OIDC logins, MFA, or API authorization still work. Add least-privilege synthetic checks using synthetic data, ensuring periodic probes trigger no business side effects.

## 14. Recording Findings and Treatment Decisions

A finding must give owners enough context to remediate:

```text
Finding ID:
Related threats and invariants:
Preconditions and scope:
Observed behavior with evidence:
Confirmed impact:
Unknowns or untested areas:
Root cause or hypothesis to verify:
Responsible layer and team:
Recommended action:
Regression test case:
Priority, due date, and closure criteria:
Residual risk and decision maker:
```

Example:

> F-03: Export job creation checks roles yet ignores the report's tenant. X08 created a Tenant B job using a Tenant A account in the test environment. The API team adds resource tenant checks on both job creation and result download. Close once positive controls continue passing, X08/X09 deny cleanly, and zero cross-tenant files are produced on the patched build.

Never write "improve authorization security" without naming exact paths, resources, and verifying tests.

Treatments include redesigning, narrowing scope, adding controls, removing unused flows, or formally accepting risk. Risk acceptance must record owner, rationale, bounds, review date, and invalidation triggers; never bury findings behind vague notes.

## 15. Setting Review Criteria and Running the Review Session

Walk the review from highest-impact invariants outward: admin privileges, tenant isolation, token validation, MFA/recovery, and machine identities—then operations, availability, and observability evidence.

Owners of each layer should answer:

1. Is this design intent or verified effective configuration?
2. Which test case proves behavior at this boundary?
3. Do positive controls rule out accidental passes?
4. Which configuration changes would invalidate current evidence?
5. Which remaining unknowns affect the go-live decision?

Sample sign-off criteria for the exercise:

- Zero deployment-blocking high-priority findings remain unaddressed by accountable decisions.
- Core invariants hold end-to-end evidence including negative denial cases.
- All remaining `FAIL`, `INCONCLUSIVE`, and `BLOCKED` items have explicit owners and plans.
- Conclusions are never extrapolated to untested clients, networks, or integrations.
- Evidence packages never become secret stores.

No checklist proves zero vulnerabilities exist. A meaningful conclusion states which system, at which version, has been verified to what depth, and which residual risks remain.

## 16. Maintaining the Model as the System Evolves

Re-evaluate the model whenever any of the following occur:

| Change | What to Re-Assess |
|---|---|
| Adding clients or grants | Redirect URIs, credentials, scopes, tokens, and consumers |
| Adding IdPs or editing account linking | Identity sources, trusted claims, and ownership proofs |
| Changing roles/groups/composites/mappers | Effective privileges, tenants, and token contracts |
| Adding endpoints or async jobs | Resource checks across all read/write/download paths |
| Changing MFA or recovery | Onboarding, fallbacks, credential swaps, and weak sessions |
| Changing proxies/hostnames/networks | TLS, published URLs, headers, and admin paths |
| Upgrading Keycloak or libraries | Defaults, protocol behavior, caches, and compatibility |
| Changing backup/restore or rollouts | Risk of resurrecting stale security state |
| Incidents or new findings | Assumptions, controls, and missing regression tests |

Promote suitable cases into repeatable regression tests inside change pipelines. Run disruptive fault drills on appropriate schedules and test environments rather than as continuous health checks.

This lab is complete when another reviewer can trace the chain **assets → trust boundaries → threats → invariants → controls → test cases → evidence → residual risk**. That chain grounds Keycloak design reviews in verifiable behavior while preserving clear accountability across applications, APIs, IdPs, and infrastructure.