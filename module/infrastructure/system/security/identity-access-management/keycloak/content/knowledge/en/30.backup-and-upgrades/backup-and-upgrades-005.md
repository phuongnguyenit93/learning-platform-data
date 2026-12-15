# Schema, Configuration, and Protocol Behavior Changes

Upgrading Keycloak can simultaneously impact identity data, deployment configuration, and how applications exchange login messages. A process that starts up successfully proves only a small fraction of readiness: the database may have migrated, yet an OIDC client might still fail to refresh tokens, or a SAML partner might stop accepting assertions.

To upgrade safely, evaluate three distinct compatibility layers separately and then verify them together:

1. **Schema and data:** How does the new version read, convert, and write data?
2. **Configuration:** Do options, default values, and realm/client settings still carry the same meaning?
3. **Protocol behavior:** Do OIDC, OAuth 2.0, SAML relying parties, and identity federations still interact accurately and securely?

This lesson applies to Keycloak as a shared identity platform, independent of the programming language or framework of connected applications.

## 1. Compatibility Must Be Described by a Component Set

Compatibility cannot be concluded from two Keycloak version numbers alone. A deployment set also includes:

```text
Keycloak version + database version + schema state
+ enabled feature set + deployment configuration
+ realms/clients/authentication flows + themes/extensions
+ proxy/TLS/DNS + identity providers
+ clients and resource servers consuming authentication results
```

A change that is safe in a single-node topology may impose different conditions in a multi-node cluster. A feature enabled in preview/experimental mode can introduce extra upgrade constraints. A client using a modern library may stay compatible while a legacy appliance still relies on removed behavior.

Before every upgrade, read the upgrade guide, release notes, and platform requirements for the **exact source version, target version, and transition path**. Do not assume any two versions can upgrade directly or coexist in a cluster simply because they share the same major version number.

### 1.1. Four Distinct Questions

| Question | Required Evidence |
|---|---|
| Can the target version run? | Successful startup with supported platform and configuration |
| Was the data converted properly? | Rehearsal on a representative restore; schema and business-data checks |
| Do connected systems interoperate properly? | OIDC/SAML contract test suite and live identity flows |
| If an error occurs, can we revert? | Supported rollback path tested, accounting for post-cutover data |

These four answers must be documented separately. Never use one answer's result as a substitute for the others.

## 2. Layer One: Schema and Data Changes

### 2.1. What Does Schema Change?

Schema comprises the structures and constraints the database uses to store data: tables, columns, indexes, keys, and relationships. A new Keycloak version may require different structures to store configurations, users, or feature state.

Beyond DDL, upgrades may include transforming existing data. Examples of transformations to watch for:

- Adding structures to store information absent in older versions.
- Changing how a configuration or business state is represented.
- Creating indexes to support new query patterns.
- Changing default data or rules for interpreting legacy values.

These are risk categories to check, not claims that every specific release performs all of them.

### 2.2. Why Schema Cannot Be Dismissed as an Internal Detail

A migration may hold database locks, run long on large tables, or generate heavy I/O load. Timings observed in a lightly populated environment rarely reflect production.

Another migration may finish quickly yet alter data in ways the old version cannot understand. In that case, switching the image back to the old version is not a complete rollback plan.

Model to keep in mind:

```text
Before upgrade:
  Application version A ↔ schema and data state A

After upgrade:
  Application version B ↔ schema and data state B

Returning to A:
  must use a verified compatible combination of A ↔ data state
```

Never assume `B → A` can be executed by running a reverse command. Downgrade feasibility must be determined from the version's support documentation and rehearsal results. Never write ad-hoc SQL to drop columns or alter tables to "downgrade schema" during a production incident.

### 2.3. Preparing for Database Migration

Before the upgrade window, know:

- Whether the database type and version are supported by the target release.
- Data volume, free space, and resources required for migration.
- Which privileges schema migration needs and whether they can be narrowed afterward.
- Observed migration duration on a copy of representative size.
- Behavior if the process stops mid-way and recovery steps per supported procedure.
- How to detect a migration running, failing, or waiting on locks.
- Conditions under which other nodes may start or accept traffic.

Mechanisms and flags controlling migration depend on version and deployment method. Runbooks must record the exact mechanism tested. Never let multiple nodes start concurrently and race to decide migration order without verifying the coordination guarantees of that version.

### 2.4. Post-Migration Data Verification

Checks that merely compare table counts or user counts are insufficient. Verify semantic data integrity:

| Data Group | Representative Checks |
|---|---|
| Realms | Login, session, password policies, and key configurations remain accurate |
| Clients | Client authentication, redirect URIs, scopes, and protocols remain accurate |
| Users | Enabled/disabled state, attributes, required actions, and identity links remain accurate |
| Roles/groups | Membership, composite roles, and effective permissions did not shift unexpectedly |
| MFA | Authentication methods and MFA enforcement policies still apply |
| Identity brokering | External providers, mappers, and account links still function |
| Sessions | New sessions, existing sessions, and refresh behave within supported scope |

Avoid reading the database directly as a long-term integration interface. Business checks should go through admin APIs or supported protocols whenever possible. Diagnostic database queries must be controlled and never turn into out-of-band data edits.

## 3. Layer Two: Configuration Changes

### 3.1. Configuration Is More Than Environment Variables

In a Keycloak deployment, configuration can live in many places:

- Startup arguments, environment variables, and configuration files.
- Settings baked during artifact or image build.
- Realm, client, user federation, identity provider, and authentication flow data.
- Secret stores, certificates, and external keystores.
- Proxies, ingress, load balancers, DNS, and network policies.

Consequently, diffing two deployment manifests is necessary yet insufficient. You must also inspect configuration data stored inside Keycloak and surrounding systems.

### 3.2. Types of Changes to Look For

| Change Type | Risk | Remediation |
|---|---|---|
| Option renamed or removed | Failure to start, or configuration expectations no longer hold | Migrate to supported option and verify effective value |
| Default value changed | Same manifest produces different behavior | Identify relevant defaults and set explicitly where appropriate |
| Option changed application phase | Editing config leaves baked artifact with old behavior | Rebuild artifact per procedure and verify output |
| Stricter input validation | Legacy URIs, hostnames, or configs rejected | Fix config to meet security requirements; update clients |
| Feature changed support status | A relied-upon capability loses prior guarantees | Reassess risk, support conditions, and alternatives |
| Stored configuration migrated | Outcome cannot be understood from manifests alone | Compare business configs before/after and run functional checks |

An option that does not cause startup failure is not guaranteed to have the same effect as before. Verify effective configuration and actual runtime behavior while avoiding leaking secret values into logs or diff reports.

### 3.3. Pay Special Attention to Hostname and Proxy Settings

Hostname and proxy handling affect advertised URLs, issuers, callbacks, and cookies. A change here can manifest as protocol errors even when the database itself is completely healthy.

Example impact chain:

```text
Proxy forwards different headers than before
→ Keycloak infers a different external URL
→ discovery advertises an unexpected issuer or endpoint
→ clients or APIs reject tokens / callback mismatch
```

Test through the real path used by users and applications. Results from hitting an internal node directly do not represent behavior across TLS termination, public hostnames, and proxies.

Never fix an issuer error by disabling issuer checks in applications. Determine the authoritative identity URL, configure the proxy path correctly, and update contracts if the organization intentionally changes the issuer.

### 3.4. Themes and Extensions Are Part of the Upgrade Bundle

Themes, providers, and extensions may depend on interfaces or behavior of the running version. Test compatibility, error flows, MFA prompts, login pages, and required actions on the target version.

Keep matching artifacts inside the recovery set. A system whose database has been restored yet lacks login extensions is not a fully recovered system.

## 4. Layer Three: OIDC and OAuth 2.0 Behavioral Changes

A system may remain protocol-compliant while still breaking an application that relied on earlier quirks. Conversely, a security fix may intentionally reject usage that was inherently unsafe.

Testing aims to identify which contracts must stay intact, which must change, and which parties need updates. Never preserve weak behavior solely to keep legacy tests green.

### 4.1. Discovery and Issuer Identity

For a realm with a configured issuer, clients can fetch the discovery document at the corresponding path:

```http
GET /realms/example/.well-known/openid-configuration HTTP/1.1
Host: login.example.test
```

This illustrates a typical deployment path; reverse proxies or root-path configurations can alter the actual URL. Use the published URL of the system under test.

Points to compare before/after:

- `issuer` matches the trust contract of clients and APIs.
- Published endpoints are reachable over proper hostname, TLS, and proxy path.
- `jwks_uri` and advertised capabilities match actual configuration.
- Clients have a working metadata refresh mechanism rather than caching stale metadata forever.

Compare discovery documents semantically per field. JSON key ordering or order within value lists does not necessarily create a functional difference.

### 4.2. Login Flows and Client Authentication

Test the flows actually used, such as authorization code with PKCE for clients requiring PKCE, along with configured client authentication methods.

Scenarios to include:

- Successful login with valid redirect URI.
- Rejection of disallowed redirect URIs.
- Request–response binding via `state`, plus `nonce` when used in OIDC flows.
- Rejection of reused codes, expired codes, and invalid PKCE verifiers.
- Client authentication using the exact registered method; wrong methods rejected.
- Error responses returned and handled safely by applications without login loops.

If a new version tightens redirect URI rules or requires a safeguard, update the client per guidance. Never replace an exact URI with a broad wildcard pattern just to survive an upgrade window.

### 4.3. Claims and Application Token Interpretation

Token fields depend on token type, client scopes, mappers, policies, user data, and sessions. Check contracts per representative client rather than inspecting only an admin user's token.

| Component | What to Verify |
|---|---|
| `iss` | Issuer matches the trust contract |
| `aud` | Required audience appears by design; unrelated parties are rejected |
| `sub` | Subject identity is interpreted accurately by apps, including federated users |
| Timestamps | `exp`, `iat`, `nbf` if present, and clock skew are handled properly |
| Permissions | Roles, scopes, groups, or custom claims retain required semantics |
| Auth context | `acr`, `amr`, `auth_time` if used and issued per config still meet contract |
| Signature header | Algorithm and `kid` are handled by verifiers per allowed policy |

Never compare two token strings byte-for-byte. Timestamps, IDs, and signatures validly differ. Decode in a controlled test environment, verify signatures, and compare business assertions; never paste live tokens into public tools or print raw tokens into CI logs.

The mere presence of a claim also does not prove the application enforces it properly. For instance, an API must validate audience per its policy; verifying only the signature from a trusted issuer may be insufficient.

### 4.4. Signing Keys and JWKS Caching

Upgrades, restores, or key config changes can present connected parties with an uncached `kid`. Verify:

- Relying parties reload JWKS via their designed mechanism.
- Keys needed for transition periods remain published as planned.
- Still-valid tokens are handled per key rotation policy.
- Configured algorithms sit within the verifier's allowlist.
- Systems do not silently downgrade protection when signature verification fails.

Scheduled key rotation and rotation due to suspected key compromise are different scenarios. Never extend trust in a suspected compromised key just to keep old tokens working.

### 4.5. Sessions, Refresh, and Logout

These failures are easily missed when testing only a fresh login. Test state started both before and after the upgrade, within the scope supported by the release and upgrade strategy:

- How users with pre-upgrade sessions continue working.
- Whether refresh tokens remain accepted per policy or users must re-authenticate.
- Whether refresh token rotation and reuse detection behave as expected.
- Whether long-lived sessions and tokens, including offline access if used, behave properly.
- Whether idle timeouts and max lifetimes apply accurately.
- Whether logout flows used by applications succeed, including allowed responses and redirects.

Do not deduce that all APIs immediately stop accepting access tokens from a browser logout result. APIs performing local token verification may keep accepting unexpired tokens by design. Test plans must separate server-side session state at Keycloak from token validity at relying parties.

## 5. SAML and Identity Brokering Behavioral Changes

### 5.1. Contracts with SAML Service Providers

For SAML, inspect both metadata and live protocol messages. Items to review include:

- Entity IDs of all parties and relevant audience values.
- ACS URLs, bindings, and destination selection rules.
- NameID format and user mapping behavior.
- Attribute names, formats, and values required by the service provider.
- Signing, encryption requirements, and allowed algorithms.
- Signing certificates and transition plans if rotating.
- `Destination`, `Recipient`, `InResponseTo`, and time constraints per flow used.
- Federated logout if within service scope.

A service provider may cache metadata or certificates for a very long time. Thus, "new metadata looks right on Keycloak" does not prove partners updated their configuration. When changing certificates or contracts, confirm directly with critical partner teams.

Never resolve signature errors by disabling signature verification or widening clock skew indefinitely. Pinpoint config differences, clock drift, and supported capabilities on both sides.

### 5.2. Keycloak as an Identity Broker

When Keycloak receives identities from an upstream IdP, an upgrade can affect:

- Attribute mapping and existing user lookup.
- First broker login flows and account linking.
- Required actions, email verification, and external data trust policies.
- Redirects or endpoints permitted by the external IdP.
- How upstream login sessions interact with Keycloak sessions.

Test both already-linked users and first-time logins. Include email or username collision cases per organizational policy. An overly permissive auto-linking flow can introduce account takeover risks even when protocol login succeeds.

For LDAP or external user stores, test login, search, and sync within permitted scope. Rehearsal environments must block unintended writes or syncs back to production directories.

## 6. Building a Pre-Upgrade Impact Matrix

Instead of a vague note to "check compatibility," build a table with clear owners and criteria.

| Component | Current Contract | Changes That Could Affect It | Mandatory Checks | Owner |
|---|---|---|---|---|
| Customer web | Code + PKCE, registered redirect URIs | URI validation, cookies, sessions | Login, refresh, logout, invalid URI rejection | Web team |
| Payment API | Issuer, audience, keys, and accepted roles | Claims, JWKS, algorithms | Valid token accepted; wrong audience rejected | API team |
| SAML partner | Agreed metadata, NameID, and attributes | Signatures, bindings, mappers | Login and assertion inspection at SP | Integration team |
| Workforce users | External IdP and mandatory MFA | Broker flows, mappings, sessions | Existing users, new users, missing MFA | IAM team |
| Automation clients | Client auth method and scopes | Secrets/keys, endpoints, policies | Issue valid token and reject bad requests | Service ops |
| Isolated tenants | Separated realms, domains, and permissions | Shared config, deploy templates | Identity and permission isolation across tenants | Tenant owners |

This table should categorize changes into three buckets:

1. No contract change needed, but must verify behavior stays intact.
2. Requires configuration changes or client updates prior to upgrading.
3. Intentional security policy change requiring transition planning and communication.

If temporary compatibility exceptions are unavoidable, document owner, scope, rationale, expiration date, and removal task. Exceptions must never become a permanent way to turn off security checks.

## 7. Building a Contract Test Suite

### 7.1. Select Representative Fixtures

Test fixtures should cover:

- A regular user, a multi-group user, and a disabled user.
- An MFA-enrolled user and a user with pending required actions.
- An externally federated IdP user, including first-time login.
- Public clients and confidential clients matching the types actually used.
- A SAML client with representative mappers and signature requirements.
- Two tenants with distinct permissions and data.
- Pre-upgrade sessions and tokens if the scenario expects preserving that state.

Test data must validate both allows and denials. Using only highly privileged accounts misses most authorization bugs.

### 7.2. Compare by Assertions, Not Raw Snapshots

An OIDC contract for an API can be expressed in pseudocode:

```text
For an access token issued to a representative client:
  signature verifies against trusted key source
  issuer equals agreed issuer
  audience satisfies target API condition
  token is within validity window
  required permissions appear accurately per policy

For a token with wrong audience, expired, or invalid signature:
  API denies access
```

For dynamic fields like timestamps and session IDs, use assertions or sensible tolerances. Do not force tokens and assertions to match byte-for-byte with old outputs.

An intentional change must update both the contract and test expectations. Reports must explicitly state expectation updates stem from approved requirement changes, avoiding adjusting tests merely to hide unexplained drift.

### 7.3. Run from Multiple Vantage Points

Three vantage points complement one another:

1. External client to Keycloak: public URLs, TLS, proxy, cookies, redirects, and discovery.
2. Application to Keycloak: code exchange, refresh, JWKS fetch, or used endpoints.
3. Protected resource: token verification, permission mapping, and allow/deny decisions.

Running every test directly against Keycloak will not catch an API running an outdated verification library or stale config.

## 8. Rehearsing the Upgrade on a Representative Recovery Set

A practical rehearsal workflow follows these steps:

1. Prepare a data and configuration copy with representative size, traits, and features.
2. Isolate the environment; control sensitive data access and outbound connections before booting.
3. Stand up the source version with matching artifacts, verifying baseline tests pass.
4. Create data markers and session states to track per plan.
5. Execute the exact planned upgrade sequence, recording duration and errors per step.
6. Verify schema, data, and effective configuration.
7. Run the entire mandatory contract suite, including negative tests.
8. Measure performance sufficiently to detect meaningful regressions under expected load.
9. Test rollback or recovery in an appropriate environment per defined scenario.
10. Document deviations and revise the runbook before the production window.

Never use production data in an environment with looser access controls than production. Copies containing identities, links, and secrets must be protected accordingly. When transforming or masking rehearsal data, understand which conditions are no longer tested as-is—such as exact identity links or key verification.

### 8.1. Metrics to Record

| Metric | Purpose |
|---|---|
| Schema and data migration duration | Estimate outage window and spot locks/load |
| Startup-to-readiness time | Distinguish process start from service readiness |
| Login error rate per client/realm | Catch failures masked by aggregate success rates |
| Code exchange, refresh, and client auth errors | Spot protocol behavioral shifts |
| Login and token issuance latency | Catch post-upgrade performance degradation |
| Configuration and permission drift | Spot unintended changes |
| Rollback time and data loss window | Confirm real-world recoverability |

## 9. Choosing a Deployment Strategy by Support Level

### 9.1. Maintenance Window Upgrade

One approach is halting incoming changes, stopping nodes per runbook, taking a consistent recovery point, upgrading, verifying, and reopening service. Pin down exactly when writes are blocked, when backups are taken, and which data might still arise afterward.

This approach has clearer downtime boundaries yet still requires budgeting migration, verification, and error handling time. Never spend the whole window on migration before even starting protocol checks.

### 9.2. Rolling Node-by-Node Upgrade

Use only when the exact version pair, topology, features, and current upgrade guide support it. Assess compatibility across schema, data, sessions, intra-cluster communication, and shared state.

Never assume a load balancer hides all differences between two versions. An old node can write data a new node interprets differently, or vice versa, even when both return HTTP success.

### 9.3. Parallel Environments and Traffic Switching

Standing up a new environment allows verifying artifacts and config before shifting traffic. However, data strategy remains the central question:

- If both environments share one database, supported compatibility guarantees must cover that exact combination.
- If using two database copies, solve data freeze timing, new writes, and authoritative write ownership.
- Letting both sides accept writes and merging afterward is not a safe assumption for identity data.
- Issuers, cookies, keys, sessions, and federation configs need clear transition plans.

Fast traffic switching does not automatically create fast rollback. Once the new side accepts user, password, or permission writes, reverting to old data risks losing those changes.

## 10. Defining Rollback Boundaries

Define decision milestones before deployment:

```text
Milestone A: before schema migration
  → can abort deployment using tested procedure

Milestone B: schema migrated, before opening to new writes
  → if recovery is needed, restore prepared compatible version and data set

Milestone C: new version has accepted identity writes
  → restoring old copy risks data loss; requires decision and security reconciliation
```

This is a mental model; exact capabilities at each milestone depend on supported versions and methods.

A complete rollback plan must specify:

- Trigger conditions: security defect, bad permissions, login outage, or threshold breach.
- Decision authority and deadline within the deployment window.
- Which dataset, artifacts, and configuration will be used.
- How post-recovery-point data will be handled.
- Which account locks, permission revocations, MFA changes, or secret rotations must be reconciled.
- Expected behavior for existing sessions and issued tokens.
- How to verify the old/retired environment stops receiving unintended writes.

If only one client group hits a config bug with a low-risk fix, rolling forward may be wiser than restoring the entire dataset. Decisions must weigh impact severity, fix time, confidence, and security risk—never blindly apply slogans like "always rollback" or "always fix forward."

## 11. Example: Process Running Yet API Contract Broken

Suppose after an upgrade:

- Keycloak starts successfully.
- Users can log into the web UI.
- An API returns authentication errors for one group of clients.

Checking only health endpoints and the login screen would falsely mark the upgrade complete. Systematic investigation:

1. Identify affected clients and realms; avoid logging sensitive tokens to shared logs.
2. Check which condition the API rejects: signature, issuer, audience, timestamps, or permissions.
3. Compare scope/mapper config and before/after test tokens against contract assertions.
4. Inspect discovery, JWKS, and API caches over the actual network path.
5. Cross-check known release changes and deployment config deltas.
6. Apply a config or app fix aligned with the security contract; rerun both allow and deny cases.

For example, if an API's required audience stopped being issued due to mapper drift, fix token issuance to match design. Disabling audience validation on the API turns a compatibility bug into an access-control vulnerability.

Another case is an API failing to fetch new keys because JWKS access was blocked. Fix trust and key-fetch connectivity per design rather than allowing unverified tokens.

## 12. Criteria for Opening Traffic

Write criteria before the upgrade window:

- Database migration finished with no unexplained errors.
- Platform version, features, and artifacts match the rehearsed bundle.
- Effective configuration matches approved changes; no secrets leaked in evidence.
- Mandatory OIDC/SAML, MFA, federation, and service client flows pass.
- Negative checks for permissions, wrong tenant, bad issuer/audience, and invalid requests pass.
- Session and token behavior verified per plan, or forced re-login pre-approved.
- Performance meets defined thresholds and observability is active.
- Recovery plan remains viable at the current milestone; decision-makers know what data would be lost if invoked.

Post-cutover monitoring must break down by realm, client, protocol, and user group as needed. A low aggregate error rate can mask a total login outage for a smaller tenant.

## 13. Common Operational Mistakes

| Mistake | Consequence | Better Habit |
|---|---|---|
| Changing only the image tag | Misses schema, config, and dependencies | Upgrade a verified component bundle |
| Reusing old config without reading changes | Defaults or options behave differently | Diff configurations and confirm effective values |
| Testing on a tiny database | Underestimates migration duration | Rehearse with representative scale and traits |
| Running two versions writing together without support | Data corruption and incompatible cluster state | Follow the strategy supported for that exact version pair |
| Running old version on new schema to roll back | Startup failures or unsupported data behavior | Restore a tested compatible version–data bundle |
| Testing only fresh logins | Misses refresh, existing sessions, and logout | Include pre/post-upgrade state fixtures |
| Fixing clients by turning off security checks | Introduces issuer, audience, or signature vulnerabilities | Fix contract and configuration root causes |
| Assuming new metadata means partners updated | SAML or OIDC integrations still fail on consumers | Verify both issuing and consuming sides |
| Ignoring writes occurring after opening service | Resurrects old permissions or passwords | Define rollback milestones and reconcile security state |

A Keycloak upgrade is complete when data migrates cleanly, meaningful configuration is verified, and relying parties continue executing identity contracts securely. Evidence must cover both allowed actions and denied actions, backed by a recovery plan suited to actual data state.
