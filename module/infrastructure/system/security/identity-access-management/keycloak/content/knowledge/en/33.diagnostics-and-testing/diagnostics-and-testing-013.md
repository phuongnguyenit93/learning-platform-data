# Testing key rotation, instance loss, and data recovery

A highly available IAM platform must keep authenticating, issuing tokens, and enforcing permissions when signing keys rotate, an instance goes down, or data must be restored. These three capabilities relate yet do not substitute for one another: multiple instances do not protect against deleted data, backups do not guarantee APIs handle new keys properly, and successful key rotation does not prove sessions survive node loss.

In the **Diagnostics and Testing** chapter of the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_KEYCLOAK` module, this lesson covers designing these three test groups, gathering evidence, and defining passing criteria. The content focuses on Keycloak and OIDC/SAML applications, independent of application implementation language or framework.

## 1. Learning outcomes

After this lesson, you can:

- Prove new tokens use new keys while old tokens follow transition policy.
- Measure the impact of losing one instance on login, refresh, sessions, and business APIs.
- Restore an environment from backup and verify correctness of identities, keys, and permissions.
- Distinguish full service recovery time from the moment a server merely reports ready.
- Spot security states that could roll backward after a restore.

UI details and behaviors reference Keycloak 26.8.1 documentation and official operational guides. Inventory actual versions, features, and state-storage models before executing scenarios.

## 2. Establishing the test contract

Every test needs an observable goal, blast radius, and path back to stability. Never treat "saw no errors" as the sole criterion.

| Test group | Primary question | Required evidence |
| --- | --- | --- |
| Signing key rotation | Do issuer and verifiers transition to the new key properly? | Token `kid`, app JWKS/trust, old and new token outcomes |
| Instance loss | Do remaining instances serve properly when a node vanishes? | Routing, sessions, error rate, latency, and load capacity |
| Data recovery | Does the restored copy hold complete data and preserve security state? | Recovery point, identities/permissions/keys, test cases, and reconciliation |

In a lab, use a test realm and synthetic data. When testing clusters, topology must reflect the model being verified: multiple instances, database, caches, load balancer, and relevant integrations. Running two processes in local mode does not constitute a meaningful HA test.

Keycloak documentation notes `start-dev` uses local caches and does not enable distributed caches like production environments. See [configuring distributed caches](https://www.keycloak.org/server/caching).

Before starting, record:

- Version/image, feature flags, cache config, and session storage model.
- Instance count, host/zone distribution, and shared data sources.
- Issuer, test clients, test APIs/SPs, and token/assertion validation modes.
- Key cache TTL/refresh mechanisms at each consumer.
- Availability targets, RTO, RPO, and test abort conditions.
- Owner or procedure responsible for rollback if outcomes diverge.

## 3. Preparing journeys and reference data

A passing health endpoint does not prove users can complete work. Prepare representative journeys:

| Journey | State to prepare |
| --- | --- |
| Fresh login | No existing Keycloak or application session |
| Active SSO | Valid existing session prior to injecting fault |
| Refresh | Valid refresh token with known expiration |
| JWT-based API | Old access token, API holding warmed key cache |
| Introspection-based API/service | Backend credentials and connectivity per active model |
| SAML | SP holding trust/certificate matching real deployment |
| In-flight login | Paused midway before completing flow |
| Admin | Read and write operations on synthetic resources |

For restore tests, create deliberate markers: a pre-backup user, a post-backup user, a role revoked post-backup, and an account disabled post-backup. These prove the restored point-in-time and catch reverted security state.

Do not use only a super-admin account. Include standard users, under-privileged users, and cross-tenant identities to verify boundaries hold after incidents.

## 4. Testing key rotation: identifying the exact key type

In this lesson, "key rotation" mainly refers to rotating a realm's signing keys. It differs from rotating TLS certificates, client secrets, or external IdP keys.

| Component | Where used | Who must adapt |
| --- | --- | --- |
| Realm signing key | Signs tokens or messages per protocol config | APIs, OIDC clients, SAML SPs, and Keycloak on relevant steps |
| TLS certificate | Protects HTTPS transport | Browsers/clients and connection trust stores |
| Client secret or client key | Authenticates a client | Client and authenticating endpoint |
| External IdP signing key | Keycloak validates broker responses | Keycloak and provider trust settings |

Rotating HTTPS certificates while keeping the same token signing key is not evidence of testing realm rotation. Likewise, realm JWKS does not cover an SP pinning a separate SAML certificate.

### 4.1. Active, passive, and disabled

Keys selected for new signatures can transition to a new key via provider priority/config. Old keys stay passive to verify earlier signatures; disabling Active differs from disabling Enabled. See [managing and rotating realm keys](https://www.keycloak.org/docs/26.8.1/server_admin/#_realm_keys).

Do not look solely at an Active label on a provider and assume every new token uses it. Inspect `kid` in actually issued tokens, algorithms, key usage, and relevant client configs.

### 4.2. Overlap window

```mermaid
sequenceDiagram
    participant C as Test Client
    participant K as Keycloak
    participant A as Test API
    C->>K: Obtain token T1 signed by K1
    C->>A: Call API with T1
    Note over K: Switch new signing to K2, keep K1 for transition
    C->>K: Obtain token T2
    K-->>C: T2 carries K2 kid
    C->>A: Call with T2
    A->>K: Refresh key set as needed
    C->>A: Call again with T1 within allowed window
```

Retention time for the old key must account for all artifacts still depending on it: access tokens, refresh/offline tokens, cookies, or time-bounded messages. Using only access token lifespan for the whole transition window can miss other paths.

If business policy accepts terminating old sessions by requiring re-authentication, document that as the expected outcome. Never let testers assume every session must survive removing an old key indefinitely.

## 5. Verifiable key rotation scenario

### Phase A: Capture baseline

1. Record `kid` and algorithm of a current test token, called `T1` with key `K1`.
2. Confirm `T1` is accepted by target APIs/SPs when properly authorized.
3. Record key/trust sets currently held by each app and cache state.
4. Confirm tokens with invalid signatures or wrong issuers remain rejected.

For OIDC, inspect the public key list in a lab via discovery. Example in POSIX shell using `curl` and `jq`:

```bash
ISSUER='https://login-test.example.com/realms/resilience-lab'

JWKS_URI=$(curl --fail --silent --show-error \
  "${ISSUER}/.well-known/openid-configuration" |
  jq --exit-status --raw-output '.jwks_uri')

curl --fail --silent --show-error "$JWKS_URI" |
  jq '.keys | map({kid, kty, alg, use})'
```

This command shows only public key metadata. Never output private keys or attach secret-bearing backup files to test reports.

### Phase B: Transition to the new key

In the test realm, add or configure a new key provider matching the needed algorithm, set appropriate priority/active state, and keep the old key during transition. After the change:

- Issue fresh token `T2` and confirm `K2`'s `kid`.
- Call the API with `T2` while the API still holds a warmed old-key cache.
- Test on a freshly started application instance with a cold cache.
- Call again with `T1` within the still-permitted policy window.
- Refresh via valid flow and observe new tokens signed by the expected key.

Do not assume every library immediately re-fetches JWKS upon seeing a new `kid`. Check cache settings, refresh mechanisms, and reload rate limits on each consumer. APIs using static certificates need corresponding trust updates.

### Phase C: End transition

Before removing the old key, inventory tokens, sessions, or integrations still depending on it. Test in a lab first with shortened lifetimes and document which paths keep working and which require re-authentication.

Once an old key is disabled or removed from publication, an API caching the old public key can still verify an unexpired JWT if its architecture lacks other revocation mechanisms. Dropping a key from JWKS is not an instant revocation broadcast to all consumers.

For SAML, verify whether SPs ingest and trust the new signing certificate via their deployed mechanism. One successful OIDC login does not substitute for SAML testing, especially when SPs update metadata manually or pin certificates.

### Passing criteria

| Test case | Expected result |
| --- | --- |
| New token post-rotation | Uses exact new key and accepted by valid recipients |
| Old token during transition window | Behaves per published policy |
| API with pre-warmed cache | Picks up new key within target timeframe |
| API with cold cache | Loads trust properly and verifies new token |
| Invalid token | Remains rejected |
| Retiring old key | No impacts outside assessed scope |

Routine rotation and compromised-key response are different scenarios. For a suspected compromised key, long transition windows may be unacceptable; test emergency key replacement alongside trust termination and recipient token handling. Never treat a smooth rotation test as proof of compromised-key readiness.

## 6. Testing single-instance loss

### 6.1. Instance loss differs from full service outage

Two instances sharing one database do not prove database fault tolerance. Two pods on one host do not prove host-loss tolerance. Document the exact fault boundary being simulated.

For single-instance tests, keep other components healthy to isolate the impact of that node vanishing. Only after understanding isolated effects should you design combined fault scenarios fitting the architecture.

### 6.2. Separating planned stop from abrupt termination

| Stop type | What is being verified |
| --- | --- |
| Graceful shutdown | Readiness, connection draining, finishing in-flight requests, and coordinated stop |
| Abrupt termination | Dead-node detection, traffic rerouting, and handling incomplete state |
| Host/zone loss | Failure domain scope, replica placement, and remaining capacity |

A clean graceful-shutdown test does not replace an abrupt process-kill test. Conversely, brief errors on in-flight requests during abrupt node loss may fall within agreed error budgets; measure impact duration and return to steady state.

Keycloak's reverse proxy docs describe shutdown delay and wait intervals for draining requests/caches. Tune these intervals to match load balancer health-check detection speed rather than copying defaults across topologies. See [graceful HTTP shutdown](https://www.keycloak.org/server/reverseproxy#_graceful_shutdown).

### 6.3. Test procedure

1. Generate representative load and record baseline logins, refreshes, errors, and latency.
2. Prepare active sessions, an in-flight login, and tokens calling APIs.
3. Target one test instance and execute the planned stop mode in a controlled environment.
4. Measure when the load balancer stops routing new requests to that instance.
5. Test fresh logins, SSO reuse, refreshes, and in-flight journeys.
6. Monitor load on surviving nodes and the database under degraded state.
7. Restore the instance, verifying readiness and cluster re-join before taking traffic.
8. Reconcile data and ensure no unintended permission changes or duplicate users occurred.

Do not put broad kill commands into generic runbooks for every environment. Fault injection must target the chosen workload with clear recovery; broad resource deletion can corrupt the test scope itself.

## 7. Verifying sessions and state during node loss

Separate at least three state categories:

- **Completed user sessions:** relevant to SSO and refresh.
- **In-flight authentication sessions:** relevant to steps mid-login or auth actions.
- **In-flight requests and tasks:** may be partially completed when the node drops.

Durable session storage does not automatically mean in-flight authentication sessions persist under the same mechanism. Behavior depends on version, features, and cache/storage configs; see [single-cluster HA concepts](https://www.keycloak.org/high-availability/single-cluster/concepts).

In results, classify clearly:

| Observation | Meaning to assess |
| --- | --- |
| API calls using old access tokens still work | API may verify locally; does not prove Keycloak still issues tokens |
| Refresh succeeds via another node | Evidence of token issuance path and session state survival |
| In-flight flow must restart | Compare against target SLA and authentication-session storage model |
| Only sessions pinned to old node suffer prolonged errors | Inspect routing, affinity, discovery, and cluster state |
| Surviving nodes overload | Insufficient spare capacity for degraded operation |

Sticky sessions can help performance or reduce remote state lookups, yet do not replace fault tolerance. Test users failing over to surviving nodes after the serving node disappears.

Health checks play distinct roles for startup, liveness, and readiness. Route traffic to new instances only after appropriate checks pass; green readiness does not replace user-journey testing. See [health checks](https://www.keycloak.org/observability/health).

## 8. Designing backups and recovery criteria

### 8.1. Inventorying data needed for recovery

An IAM platform needs more than a realm dump:

| Component | What to confirm |
| --- | --- |
| Database | Users, credentials, realms/clients, roles/groups, links, and persisted state per architecture |
| Signing keys and key sources | Are keys or external key-store references still usable? |
| Integration secrets and credentials | Connections to database, IdPs, email, clients, and related services |
| Deployment configuration | Compatible image, features, hostname, proxy, cache, and schema |
| Themes/providers if any | Exact versions and assets matching deployed behavior |
| External identity sources | Which data lives in LDAP/IdP and sits outside Keycloak backups |
| Audit evidence | Where reconciliation history lives and whether it is independent of restore state |

If using external key stores, a database backup holding references may be insufficient to sign tokens post-restore. Verify permissions and presence of exact key versions in that system.

Keycloak documentation warns realm import/export has consistency limits and omits complete sessions, workflow state, token revocations, or events. Never use a realm export as proof of full system backups. See [Importing and exporting realms](https://www.keycloak.org/server/importExport).

### 8.2. RPO and RTO need measurable milestones

**RPO** defines maximum acceptable data loss. **RTO** defines maximum acceptable time to restore service per defined criteria.

For example, with a 5-minute RPO and 30-minute RTO target, specify:

- Incident timestamp marking the measurement start.
- Usable backup archive and WAL/recovery log chain.
- Latest verified mutation present in the restored copy.
- RTO completion condition: login, token issuance, and authorization checks pass—not just process startup.

These numbers are design examples, not Keycloak guarantees. Scheduled backups every 5 minutes do not prove a 5-minute RPO if backups fail, haven't shipped off-site, or fail to restore.

## 9. Data recovery scenario in an isolated environment

### Phase A: Establish data markers

1. Create synthetic users/roles/clients with identifiable markers for reconciliation.
2. Execute backup via database and related component procedures.
3. Post-backup, create an extra user, revoke a role, disable an account, and log these markers in independent test evidence.
4. If testing rotation interactions, create a new key post-backup and record its token `kid`.

### Phase B: Stand up the restored copy

Restore into an isolated environment with separate database and networking. Block unintended side effects like sending real emails, calling live provisioning systems, or writing to production directories.

Keep version/schema and config compatible with the backup. If test issuer must match to test pre/post tokens, use isolated DNS and networking for test clients. If issuer changes, note explicitly that old tokens failing due to issuer mismatch may be proper behavior rather than corrupted data.

Never expose a restored copy holding production keys and identities on endpoints trusted by live applications before completing recovery procedures. The test environment must restrict both outbound traffic and token recipients.

### Phase C: Functional and integrity verification

- Sign in using all in-scope methods: password, MFA, broker, SAML/OIDC.
- Issue tokens, check issuer/audience/roles, and call test APIs.
- Test client credentials, key sources, test LDAP/IdPs, and test email.
- Reconcile representative users, groups, roles, broker links, and memberships.
- Check pre/post-backup markers to verify the true restored point-in-time.
- Measure total elapsed time until every acceptance condition passes.

An error-free database restore is only a data-layer result. It does not prove Keycloak can sign tokens, apps trust the right keys, or accounts hold exact permissions.

## 10. Post-restore security reconciliation

Rolling back to an earlier point in time can reintroduce states that were once valid but are no longer permitted. This is easily missed when tests merely count user rows.

| Post-backup change | Issue that can appear post-restore |
| --- | --- |
| Account was disabled | Account may return to enabled state in restored data |
| Role or membership was revoked | Old privileges may reappear |
| Password or client secret rotated | Restored copy may hold earlier credentials |
| Sessions/tokens were revoked | Related state may revert or mismatch current clients |
| Signing keys rotated/removed | Old key may reappear; new key may be absent from backup |
| Workflows mutated external systems | Restored state and external reality may sit at different timestamps |

Not all architectures handle tokens identically post-restore. APIs doing local JWT verification and APIs checking backend state can return different outcomes. Test using deliberately prepared tokens/sessions and record results at the deciding component.

Before reopening service, reconcile security changes occurring after the restore point from trusted sources, then reapply per designed procedures: disable accounts, revoke rights, rotate credentials, or terminate sessions as needed. If a key was ever suspected compromised, never return it to service simply because it existed in a backup.

For restored old credentials, also check partner systems already holding newer credentials. A broken integration post-restore may reflect drift between two systems rather than a reason to allow every historical secret back.

## 11. Combined testing after individual pieces are understood

A useful lab integration scenario:

```text
T0: Backup test realm using key K1.
T1: Switch new signing to K2, retaining K1 for transition.
T2: Obtain token T2 signed with K2 and verify API accepts it.
T3: Lose one instance; verify journeys via surviving instance.
T4: Restore data in isolation to T0.
T5: Reconcile keys, sessions, and permission changes after T0.
```

This scenario surfaces questions isolated tests miss:

- Does the restored copy know key K2, and how do clients caching K2 behave?
- Are tokens issued after T0 still aligned with the restored system's issuer, keys, and session state?
- Was key K1—removed for security reasons after T0—reintroduced by the backup?
- From which authoritative source are post-T0 permission revocations identified and reapplied?
- Did external tasks already execute that restored state might attempt re-running?

Not all old and new tokens must keep working post-restore. The true requirement is policy-defined behavior, no reopened unauthorized permissions, and a valid recovery path for users.

## 12. Failure symptoms and investigation directions

| Symptom | Priority investigation direction |
| --- | --- |
| New tokens fail while old tokens still work | New key cache/trust, `kid`, algorithm, and JWKS |
| Only one API/SP fails post-rotation | How that specific app refreshes keys/certificates |
| Node loss causes prolonged errors for one session group | Routing, affinity, clustering, and session state |
| Readiness green, yet login/refresh fails | IAM journeys and dependencies required for that step |
| Restore finishes, unable to sign tokens | Key sources, secrets, access rights, and provider config |
| Users/roles look intact, permissions wrong | Backup timestamp and unreconciled security mutations |
| Only post-backup tokens fail | New keys/sessions/config absent from restored snapshot |
| External side effects duplicate | Workflow state and cross-system idempotency controls |

Change only one variable when diagnosing an unclear failure. Restarting the entire cluster, clearing caches, and rotating keys simultaneously can make symptoms disappear without yielding evidence of root cause or recurrence risk.

## 13. Result record and acceptance criteria

Every test should share a consistent record template:

```text
Objective and fault scope:
Version/topology/configuration:
Reference data and tokens:
Event start timestamp:
Observations across Keycloak, proxy, app/API/SP:
Impact metrics and recovery time:
Data or permission discrepancies:
Completed reconciliation and recovery steps:
Outcome: pass / fail / insufficient evidence
```

Never store private keys, credentials, or active bearer tokens inside records. Use `kid`, timestamps, request IDs, and test account identifiers for correlation where sufficient.

A passing conclusion must state its limits: testing single-instance loss does not prove zone-loss tolerance; a lab restore does not prove all external dependencies recovered; a warm-cache API test does not prove cold-start APIs fetch keys.

Final outcomes must prove both service continuity and access-control integrity. A system is well-recovered only when legitimate users have a working path back in, identity state is reconciled, and prohibited permissions do not reappear outside policy.
