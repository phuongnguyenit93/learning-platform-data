# Testing and Containing the Impact of New Features

A new IAM feature can alter how users sign in, which permissions appear in tokens, administrative capabilities, or when accounts are revoked. In Keycloak, effects can also spread across multiple OIDC/SAML applications, identity providers, realms, and tenants. Consequently, a server starting cleanly and a single account logging in are only preliminary signals.

In the **Advanced Features** chapter of the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_KEYCLOAK` module, this lesson presents how to turn a change into a scoped experiment, verify security boundaries, and expand usage based on evidence. The methodology applies to IAM platforms broadly, independent of integrated application languages or frameworks.

## 1. Learning Outcomes

After this lesson, you will be able to:

- Define the actual blast radius of a change before enabling a feature.
- Design a test suite covering valid behaviors, behaviors that must be rejected, and disruption scenarios.
- Choose an isolation level matched to impact on realms, clients, data, and shared infrastructure.
- Define measurable stop criteria and expansion criteria for trials.
- Distinguish configuration rollback, software rollback, and data recovery.

You need to understand realms, clients, users, roles, groups, authentication flows, sessions, and tokens. You should have a test environment with accounts, email, and sample apps controlled by the testing team.

## 2. Starting from a Change Contract

Never describe a test merely as "enable feature X." Write down observable changes, who is included, and what must remain unchanged.

For instance, a team wants to pilot a policy requiring stronger authentication when accessing financial report exports. A contract might be:

| Component | Content to define |
|---|---|
| Objective | Users authorized to export reports must complete the required authentication level before using the function |
| Pilot group | One test client and a registered set of internal test accounts |
| Data scope | Synthetic data, disconnected from real export jobs |
| Behavior to preserve | Other clients continue using the existing policy |
| Rejection cases | Missing business permission, insufficient authentication level, wrong tenant, or wrong-audience token |
| Stop criteria | Any evidence of authentication bypass or cross-tenant access |
| Exit path | Remove enforcement on the test client and re-verify baseline behavior |

This contract separates two questions: did the user authenticate strongly enough, and is that user authorized for the business action? A feature strengthening authentication does not grant permission to view reports.

For other features, adapt the contract accordingly: Workflows require bounding administrative impact; token exchange requires pinning subject and audience; organization features require verifying membership and tenant boundaries. The framing stays constant while the test suite adapts to the impact surface.

## 3. Reading Support Status and Pinning Versions

Keycloak classifies features by support status and may ship multiple versions of the same feature. Specifying only the feature name without a version can cause the selected version to shift during upgrades. Documentation also distinguishes features enabled by default, features requiring activation, and the preview group. Check the [guide on enabling and disabling features](https://www.keycloak.org/server/features) for your exact deployment version.

In the test record, note separately:

- Keycloak version and image or package identifier.
- Feature name, feature version, and support status in that release.
- Relevant build options, runtime options, and realm/client settings.
- Versions of themes, providers, or integration tools if used.
- Migration notes affecting data fields, tokens, sessions, or administration mechanisms.

Even a supported feature needs testing within your architecture. A preview feature succeeding in a lab does not become proof of production supportability.

When using the feature list mechanism, declaration syntax may look like the following; replace `<...>` values with names and versions existing in your running release:

```text
bin/kc.[sh|bat] build --features="<feature-name>:<version>"
```

Never enable the entire `preview` group just to test one specific capability. Introducing multiple new features simultaneously multiplies potential failure causes and invalidates comparisons. For features already enabled by default, testing may involve client or realm configuration rather than adding a build flag.

## 4. Mapping Impact Before Choosing Isolation

Impact scope is the set of identities, applications, data, and resources that could be altered or disrupted. It is not merely the percentage of requests routed to a new node.

| Layer | Example change | Potentially affected parties |
|---|---|---|
| Single client | Mapper, scope, supported flow override | Users and APIs of that client |
| Single realm | Session policy, default login flow | Multiple clients in the realm |
| IAM data | Roles, memberships, credentials, workflow state | Accounts and synchronized systems |
| Build/server | Feature, provider, platform config | All realms running on the deployment |
| Shared infrastructure | Database, cache, proxy, email, IdP | Both pilot and non-pilot groups |
| Consuming apps | Claim checks, callback handling, logout | Application users and APIs |

For each layer, record both security impact and availability impact. For instance, a workflow targeting only 20 users can still send real emails, call external services, or spike load on a shared database. A small user set does not guarantee small infrastructure impact.

```mermaid
flowchart TD
    A[Planned change] --> B[Identify touched configuration and data]
    B --> C[Select isolation level]
    C --> D[Test valid and rejected flows]
    D --> E[Rehearse disruption and recovery]
    E --> F[Apply to pilot group]
    F --> G{Criteria met?}
    G -->|Yes| H[Expand scope incrementally]
    G -->|No| I[Halt and recover per plan]
```

## 5. Isolation Levels and Their Limits

### 5.1. Test Client Within the Same Realm

This helps when the running version permits scoping changes to one client, such as a mapper or corresponding flow setting. It preserves many realistic conditions: same issuer, same users, and same infrastructure.

However, isolation must be proven. If you edit a shared client scope or modify the realm's default flow, other clients can change too. Before testing, inventory references to every configuration resource you intend to modify. Where appropriate, use a configuration copy bound solely to the test client, then verify final bindings.

### 5.2. Test Realm on the Same Deployment

A dedicated realm separates most IAM configuration and data for the test. Yet it still shares server resources and may share databases, proxies, or email services with other realms.

A new realm also has a different issuer and does not reproduce existing sessions, credentials, or history from the active realm. An app succeeding against a test realm does not prove all legacy clients will remain compatible after policy changes in the real realm.

### 5.3. Isolated Test Deployment with Dedicated Data and Integrations

For server-level feature, provider, schema, or state-storage changes, a separate environment typically provides cleaner verification and recovery. Provision dedicated test databases, caches, email, and IdP connections when those components fall within the risk surface.

Never connect a test instance to the production database and call it an isolated environment. Two deployments pointing at the same data can still interfere with each other; incompatible versions or settings can also corrupt shared operation.

### 5.4. Pilot Group in Production

Proceed here only after happy paths, rejections, and recovery have proven evidence in an appropriate test environment. The pilot group must define explicit selection rules: which clients, user groups, tenants, or organizations are included, who can alter membership, and how to leave the pilot.

Do not assume every feature supports per-user or per-client rollout. A build-level feature does not become a per-user flag merely because you create a group named `pilot`.

## 6. Building Meaningful Datasets and Baselines

A baseline is the pre-change comparison state. Capture relevant behaviors, configuration, and metrics rather than just screenshotting a successful login.

Prepare representative accounts:

| Account | Purpose |
|---|---|
| Standard user with business permission | Verify valid happy path |
| Standard user lacking business permission | Verify new feature does not escalate privileges |
| User without additional factor enrolled | Verify onboarding and rejection paths |
| User belonging to another tenant | Verify data isolation |
| Disabled or permission-revoked user | Verify existing sessions and tokens |
| User linked from a test IdP | Verify brokering, mapping, and account linking |
| Delegated admin with restricted rights | Verify scoped administrative rights |
| Test service account if relevant to feature | Verify machine-to-machine path |

Separate environment admin identities from identities used to prove least privilege. If every test runs as a realm administrator, you can miss authorization bugs affecting regular users.

Record baselines of real journeys: fresh login, SSO reuse, refresh, logout, credential recovery, and post-login resource access. Synthetic accounts and data let you repeat tests without sending notifications or altering real users' permissions.

## 7. Test Matrix: Valid Evidence Must Accompany Rejection Evidence

### 7.1. Protocols and Applications

You do not need to run every protocol for every feature. Pick paths the change can affect, while retaining key regression tests for clients sharing the realm.

| Surface | Valid case | Case that must be rejected or handled explicitly |
|---|---|---|
| OIDC Authorization Code | Valid callback, PKCE compliant with policy | Unlisted redirect URI, bad or reused code, invalid PKCE when required |
| API token validation | Valid signature, issuer, audience, and lifetime | Wrong issuer/audience, expired, or invalid signature |
| Sessions and refresh | Valid refresh under permitted conditions | Invalid token, wrong client, or invalidated session per policy |
| SAML | Assertion reaches right SP with matching identity and assurance | Invalid signature or audience, out-of-window assertion, replay per SP mechanism |
| IdP linking | User mapped accurately and linked per policy | Another account claiming same email to hijack link |
| MFA and recovery | Completes challenge, enrollment, and recovery per workflow | Bypassing challenge via another login or recovery path |
| Administration | Authorized user edits allowed resources | Restricted admin editing out-of-scope users/clients |
| Tenant | User accesses assigned tenant's resources | User altering claims or tenant parameters to read another's data |

In OIDC cases, the application must enforce login-flow protections per its library and active policy; Keycloak does not verify the application's own callback on the application's behalf. In SAML cases, test the SP side too because assertion acceptance happens at the consumer.

Merely decoding a JWT to inspect claims is not token validation. Evidence must pass through the real API or application validator and record resource allow/deny outcomes.

### 7.2. Permissions and Data

If the feature changes roles, groups, scopes, claims, or memberships, inspect both before and after the change. A token with properly formatted new claims can still carry excessive permissions.

Focus on security invariants:

- Regular accounts do not gain admin rights from test configuration.
- User-editable data never becomes approval evidence granting privileges.
- A token intended for one resource is never automatically accepted at another.
- Users or admins of tenant A cannot read, write, or grant rights in tenant B.
- Accounts processed through lifecycle offboarding do not unexpectedly regain permissions via another sync source.

### 7.3. Disruption Scenarios

A new feature must behave predictably when dependencies fail. In an appropriate test environment, simulate slow IdPs, email failures, single-node loss, or restarts mid-stateful step.

The goal is not forcing every request to succeed. The goal is avoiding unintended permissions, avoiding lost change trails, and enabling procedural recovery. For example, an admin task retried after a timeout must not spawn multiple independent grants if business rules permit only one.

## 8. Minimal Automated Check Example

The snippet below uses a POSIX-compatible shell with `curl` and `jq`, run from a test machine that can reach the lab environment. It verifies discovery returns the expected issuer and required endpoints:

```bash
EXPECTED_ISSUER='https://login-test.example.com/realms/feature-lab'

curl --fail --silent --show-error \
  "${EXPECTED_ISSUER}/.well-known/openid-configuration" |
  jq --exit-status --arg issuer "$EXPECTED_ISSUER" '
    (.issuer == $issuer) and
    (.authorization_endpoint | type == "string") and
    (.token_endpoint | type == "string") and
    (.jwks_uri | type == "string")
  '
```

This checks connectivity and metadata; it does not verify user login or resource access. For interactive journeys, use a browser or suitable test harness to execute the Authorization Code flow properly and observe outcomes at the application.

A valuable test case should follow a structure like:

```text
Preconditions:
  user_pilot holds export-report permission in tenant A
  user_pilot has not completed the authentication level required for this action

Actions:
  log in through test client
  request report export for tenant A

Verification:
  before completing challenge -> report is not generated
  after completing appropriate challenge -> tenant A report is generated
  switch target resource to tenant B -> rejected

Evidence:
  test case ID, applied config, application/API outcome
  related events and timestamps with sensitive data removed
```

This test case is effective because it proves both the authentication requirement and the business authorization boundary. Checking only that an MFA prompt appeared can miss an API still accepting requests that bypassed that screen.

## 9. Using Health, Metrics, and Synthetic Journeys Properly

Health endpoints indicate whether an instance has started and is ready to serve requests. Endpoints like `/health/started`, `/health/live`, and `/health/ready` serve distinct roles; passing readiness does not prove a new authentication or authorization flow works properly. See [official health checks](https://www.keycloak.org/observability/health).

Metrics supply operational numbers to compare before and after changes. Keycloak exposes a `/metrics` endpoint; histograms must be configured appropriately if you want to observe latency distributions. See the [metrics configuration guide](https://www.keycloak.org/observability/configuration-metrics).

Track three groups of evidence:

| Group | Example | Question answered |
|---|---|---|
| Infrastructure readiness | Startup, readiness, dependency connectivity | Can the instance serve traffic? |
| IAM journeys | Login, refresh, broker, logout | Can users complete their tasks? |
| Security invariants | Rejections, scopes, tenants, admin rights | Did the feature weaken control boundaries? |

Distinguish expected errors from regressions. Test cases deliberately presenting invalid tokens produce authentication errors as expected outcomes and should not be counted as legitimate user login failures. Conversely, a low aggregate error rate can mask a low-traffic client breaking completely.

Compare by client, journey type, and pilot group where data permits. Avoid adding user IDs or sensitive data as metric labels; high label cardinality also makes observability hard to operate. Test logs do not need raw access tokens, refresh tokens, client secrets, or recovery codes.

## 10. Setting Stop Criteria Before Expanding

A small pilot group needs enough time and behavioral variety, not merely enough request count. If a feature affects refresh or multi-day wait steps, a few minutes of observation cannot prove the full lifecycle.

The table below illustrates how to define criteria, not default Keycloak thresholds:

| Criterion | Example stop condition |
|---|---|
| Authorization | Any confirmed case allowing unauthorized access |
| Tenant isolation | Any out-of-policy cross-tenant read or write |
| Valid logins | Technical error rate exceeds baseline by 0.5 percentage points across two 15-minute windows with sufficient samples |
| Latency | p95 of the same journey exceeds agreed budget |
| Data integrity | Duplicate grants, lost memberships, or unreconcilable state |
| Recovery | Unable to revert enforcement or recover within committed SLA |

Specify the error-rate denominator, window duration, and minimum sample count. "Up 0.5 percentage points" differs from "0.5% relative increase." For low-traffic clients, combine repeated synthetic probes with longer observation instead of concluding from a handful of requests.

A confirmed security bug is a stop condition independent of availability metrics. Never keep expanding simply because the server stays green or average login rates look unchanged.

Once a phase passes, expand along one dimension at a time: add clients, add user groups, or add tenants. Each expansion must preserve comparability and identify the affected cohort.

## 11. Do Not Use Canary Pods to Bypass Cluster Compatibility Checks

Adding a new pod to an existing cluster and routing a few requests to it does not guarantee the change is isolated. Nodes can share databases, caches, and session state; a user's next request may also land on another node.

Keycloak provides an update compatibility check mechanism to determine whether a change supports rolling updates or requires recreation. Results must be generated using the full old configuration and checked against the new version/configuration. See [update compatibility](https://www.keycloak.org/server/update-compatibility).

In releases supporting these commands, the general workflow is:

```text
# Run with current deployment's version and configuration
bin/kc.[sh|bat] update-compatibility metadata --file=<metadata-file>

# Run with target version and configuration, reading saved metadata
bin/kc.[sh|bat] update-compatibility check --file=<metadata-file>
```

`<...>` are placeholders; supply full configuration and optimized flags per your release's documentation. Do not treat an update-compatibility pass as functional or security certification: it answers upgrade strategy, while your test suite still must run.

If a change does not support rolling updates, schedule a maintenance window or separate environment with a designed cutover plan. Two clusters sharing one database do not automatically form a safe blue/green setup, especially when schemas or stored state change.

## 12. Planning Rollback by Change Type

### 12.1. Reverting Applied Configuration

For example, detaching a pilot binding from a client or restoring a saved mapper configuration. Identify all modified resources and re-verify baseline behavior after reverting.

This does not automatically delete enrolled credentials, revoke roles granted by workflows, unsend emails, or invalidate existing tokens. Plan separately for side effects already produced.

### 12.2. Reverting Container Image or Package

Use only when the older version remains compatible with data and related components. Keeping the old image is necessary but insufficient. Before starting the old version, check whether migrations or new state formats were written.

### 12.3. Data Recovery

When an upgrade modified the schema, do not assume running the old binary will work. The Keycloak 26.8.1 upgrading guide notes a post-upgrade database may be incompatible with the older server, requiring database backup restoration when downgrading. See the [Upgrading Guide](https://www.keycloak.org/docs/26.8.1/upgrading/#_upgrading).

Define RPO and RTO explicitly: how much change after backup time can be lost, and how long service restoration takes. Restoring a database can also roll back recent password changes, account locks, or permission revocations. Reconcile security events occurring during that window.

### 12.4. Realm Exports Do Not Replace Full Backups

Exports help for configuration and standing up environments, yet have limits regarding consistency and included data types. Official documentation notes exports do not include full sessions, workflow states, and other operational data. See [Importing and exporting realms](https://www.keycloak.org/server/importExport).

Therefore, recovery drills must use proper database backups and stateful components in the architecture. Never wait until a rollback to discover an export only rebuilds part of a realm.

## 13. Example Measurable Rollout Plan

Suppose piloting a stronger authentication policy for a client's report export action. A complete plan can progress through these milestones:

| Milestone | Scope | Gate to advance |
|---|---|---|
| Lab | Test realm, client, and synthetic data | Happy path and all selected rejection cases pass |
| Integration | Apps/APIs using matching libraries and production-like config | Callbacks, tokens, sessions, and authorization checks work properly |
| Disruption | Slow test IdP, node restart, or scoped dependency fault | No bypasses opened; outcomes reconcilable |
| Rollback | Remove pilot config and inspect generated data | Baseline behavior restored within expected time |
| Internal cohort | Specifically selected clients/groups | Sufficient journey samples and no stop criteria breached |
| Expansion | Expand one dimension per wave | Fresh evidence evaluated before next wave |

An outcome record should capture which configuration ran, which accounts belonged to the cohort, which test cases passed or failed, and which open issues remain. Avoid concluding "everything looks good" without testing refresh, recovery paths, or IdP-linked users when those groups fall within scope.

## 14. Self-Assessment Questions

Before enabling a new feature more broadly, answer:

1. Is the change at client, realm, server, or infrastructure level, and does current isolation match it?
2. What evidence shows under-privileged users are still rejected after the change?
3. Can alternative login, recovery, or linking paths bypass the new policy?
4. Who can add an identity to the pilot group or modify condition data?
5. Are stop criteria measurable from data, including tenant boundaries?
6. Does the rollback plan handle generated tokens, sessions, credentials, permissions, and data?

Controlled experimentation turns a new feature into an operable capability: knowing whom it affects, proving what is permitted and forbidden, recognizing when to stop, and recovering cleanly when outcomes fall short.