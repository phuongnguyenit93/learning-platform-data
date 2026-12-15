# Testing When LDAP Is Slow, Failing, or Unavailable

When Keycloak uses LDAP or Active Directory for user federation, login reliability depends on Keycloak, the network, and the directory source. A single passing connection test only proves the system worked at that instant. It does not reveal what happens when LDAP takes several seconds to reply, only one directory server fails, or pooled connections become stale.

This lesson guides designing and running tests for those scenarios. The target outcome is evidence that the system fails safely, protects credentials, grants no improper permissions, and recovers without overloading the directory source. These principles apply to Keycloak independently of downstream application languages or frameworks.

## 1. Test Goals Must Cover Both Security and Availability

A configuration can be secure yet hang requests indefinitely. Another can respond fast yet silently skip a required check. Therefore, evaluate four dimensions together:

| Dimension | Question to Answer |
|---|---|
| Authentication correctness | Are unauthenticated users rejected when credentials cannot be verified? |
| Authorization correctness | Do missing groups or attributes result in overly broad default permissions? |
| Resources and latency | Does an LDAP incident hold open too many connections, tasks, or waiting requests? |
| Recovery | When the source recovers, can Keycloak resume cleanly without causing abnormal load spikes? |

Before each test, write down the expected behavior. Example:

> When all LDAP endpoints are unresponsive, new logins requiring LDAP password verification must fail within the agreed time bound, must not fall back to a weaker auth path, and must not exhaust resources serving independent realms.

Specific time bounds are driven by system requirements. Do not treat a library's default timeout as a product SLA.

## 2. Not Every Access Needs LDAP in the Same Way

An account may be visible in Keycloak while still needing LDAP to check passwords or read certain attributes. Conversely, a user with an active SSO session might skip directory password verification when accessing another client.

```mermaid
flowchart TD
    R[User Request] --> S{Valid Session Exists?}
    S -->|Yes| F[Handle per SSO Policy and Flow]
    S -->|No| A[Execute Fresh Authentication Flow]
    A --> P[Provider and Authentication Steps]
    P --> L[LDAP if Step Needs Source]
    F --> D[Read Profile or Permissions per Config]
    L --> D
    D --> T[Issue or Reject Token]
```

This diagram only depicts boundaries to test. It does not claim every flow follows identical step ordering or queries LDAP at every step.

### 2.1. Flow Categories to Test Separately

1. Unimported LDAP user with no SSO session.
2. Imported LDAP user with no SSO session.
3. User with valid SSO session accessing another client.
4. User using a refresh token.
5. User with locally managed additional credentials, such as MFA.
6. Local user independent of LDAP, if the realm actually contains such accounts.
7. Administrative search, sync, or profile-read operations requiring source access.

Do not use results from category 3 to conclude Keycloak can verify new LDAP passwords while LDAP is down. Nor use results from a local account to prove the entire realm has zero directory dependency.

### 2.2. Import and Cache Are Not Default Offline Auth Modes

An imported record may store profile data and a source link. That does not prove Keycloak holds the password needed to authenticate when LDAP disconnects.

Actual behavior depends on provider, edit mode, credentials, and authentication flows. If the organization has an outage-auth mechanism, that mechanism must be designed and tested as an explicit policy with clear user scope and assurance level.

Never automatically fall back to trying a local account sharing the same username after LDAP auth fails. Matching names do not guarantee identical identity; such fallback paths can log users into the wrong account or bypass source policies.

## 3. Classify Failures Before Simulating Them

All failures may surface to users as "cannot log in," yet resource impact and remediation differ significantly.

| Failure | Typical Symptom | Risks to Observe |
|---|---|---|
| Unresolvable DNS | Endpoint address cannot be found | Unexpected DNS timeouts and retries |
| Immediate TCP refusal | Listener down or closed port | Aggressive retry storms if errors return instantly |
| Packets silently dropped | No response on connection attempt | Requests hang until full timeout |
| TLS handshake error | Mismatched CA, SAN, expiry, or protocol | Admins tempted to weaken security settings |
| TLS succeeds but bind is slow | Server or bind processing congested | Queued connections pile up and login latency rises |
| Bind returns invalid credentials | Wrong password, expired, or source-locked account | Retries elevate account-lockout risk |
| Search slow or timed out | Bad filter, missing index, broad scope, or directory load | Profiles or groups retrieved incompletely |
| Search permission denied | Altered ACLs or bind account | Missing data mistaken for zero permissions or default permissions |
| One endpoint fails, another succeeds | Localized outage in multi-DC setup | Inconsistent failover or replica data lag |
| Stale connection severed | Firewall, load balancer, or server closed idle connection | Pool hands out unusable dead connections |

Protocol-valid credential errors differ from infrastructure failures. Do not retry both identically. A wrong password will not become valid by retrying across multiple servers.

## 4. Preparing a Test Environment with Explainable Results

### 4.1. Pin Relevant Configuration

Document before testing:

- Keycloak version and LDAP provider in use.
- Keycloak instance count, load-balancing path, and session affinity if any.
- LDAP endpoints, endpoint selection mechanism, and directory replicas.
- TLS mode, trusted CAs, and workload network path.
- Import, mapper, cache, and sync schedule settings.
- Relevant timeouts, connection pooling, and retries.
- Token lifespans, SSO sessions, and application session durations used in tests.

Option names and pooling/failover support may vary by version and provider. Check effective runtime configuration, not merely intended values in a file.

### 4.2. Use Purpose-Built Test Accounts

Prepare at minimum:

| Account | Purpose |
|---|---|
| Fresh LDAP user | Test initial lookup and first-time import |
| Already-imported LDAP user | Test paths having local record data |
| LDAP user with test permissions | Test groups, roles, and claims |
| Test bind account | Test bad credentials or missing ACLs within controlled scope |
| Approved local account | Test LDAP independence where architecture calls for it |

Do not use real admin accounts to simulate repeated bad-password attempts. Directory lockout policies can turn a load test into a real access outage.

Supply test credentials through secret mechanisms. Disable logging request bodies containing passwords, and exclude access tokens or session cookies from reports.

### 4.3. Fault Only the Target Connection Path

In test environments, use fault-injection proxies, platform network controls, or dedicated test directory servers. Ensure faults apply strictly between the test workload and target LDAP.

Do not throttle an entire network or stop shared directory servers when testing a single provider. Every test needs a clear fault-removal step, stop condition, and environment owner.

## 5. Designing Timeouts Within the Request Time Budget

A single request can traverse multiple waits:

```text
DNS
→ TCP connect
→ TLS handshake
→ Waiting for pool connection if pooled
→ Bind
→ User search
→ Additional group or attribute reads
→ Remaining flow steps
```

Depending on implementation, some steps share a timeout while others use separate timeouts or sit outside the option an admin is inspecting. Measure rather than assuming one single setting governs the entire flow.

### 5.1. Distinguish Different Limits

| Limit | What to Verify |
|---|---|
| Connection open timeout | Does TCP or related setup abort within expected time? |
| Response read timeout | Does an unresponsive bind or search abort cleanly? |
| Pool acquisition timeout | When pool is full, do requests wait forever? |
| Reverse proxy or client timeout | If the client gives up, does Keycloak backend work keep holding resources? |
| Total flow budget | Do sequential steps plus retries exceed the SLA? |

A request executing three sequential operations, each timing out after two seconds, can take over two seconds. Adding retries or multiple endpoints increases total time further.

Do not set LDAP timeouts far higher than outer proxy timeouts while expecting outer layers alone to protect resources. Observe cancellation and resource cleanup once the user-facing request times out.

### 5.2. Choose Bounds from Real Data

Too-short timeouts cause false errors during minor LDAP load spikes. Too-long timeouts accumulate hung requests when the source stops responding.

Start from normal latency distributions, expected peak load, and login SLAs. Then inject faults just below and above chosen thresholds. Good tests confirm both success rates under acceptable latency and failure completion times past thresholds.

## 6. Observing Pooling and Request Pile-Up Risks

Connection pooling reduces connection setup overhead, yet does not eliminate LDAP dependency. When each operation slows down, resources stay held longer.

An approximate model for LDAP load is:

```text
λ_LDAP ≈ λ_login × (q_mandatory + p_source_read × q_lookup)
         + λ_background
```

Where:

- `λ_login` is new login flows per second.
- `q_mandatory` is source operations required by the flow, not eliminated by profile caching alone.
- `p_source_read` is the ratio requiring extra source lookups.
- `q_lookup` is extra operations per lookup.
- `λ_background` includes syncs and related background jobs.

This is an estimation model, not Keycloak's internal algorithm. Measure actual query counts because binds, users, and groups may use separate connection paths.

By the approximate relationship between arrival rate, service time, and active resource occupancy:

```text
Average concurrent operations ≈ operation rate × average duration
```

For example, at 50 LDAP operations per second:

```text
20 ms latency → ~1 operation in flight on average
2 s latency   → ~100 operations in flight on average
```

These illustrative numbers show a slow-responding source can be riskier than an immediate connection refusal. It pins connections and waiting requests for long stretches.

Do not scale pools infinitely to hide the issue. Larger pools push more load onto an already overloaded directory server. Evaluate concurrency limits, queues, timeouts, retries, and source capacity together.

## 7. Minimum Test Matrix

Run each row below across the relevant flows from earlier in the lesson rather than using one account with an active SSO session.

| Scenario | How to Simulate in Test Environment | Outcome to Verify |
|---|---|---|
| Baseline | No fault injected | Success, latency, queries, and permissions match expectations |
| Moderate fixed latency | Inject controlled latency | System still meets SLA without abnormal error spikes |
| Latency past threshold | Delay replies beyond timeout | Requests abort within time budget |
| Packet loss or brief blip | Narrow-scope network fault | No retry storm or resource hang |
| TCP refused | Test endpoint closes listener | Failover or fast failure per design |
| TCP blackhole | Drop traffic on test path | Timeouts actually take effect |
| Invalid TLS | Test endpoint serves bad CA, SAN, or expired cert | Rejected; never downgrades to plain LDAP |
| Bad bind credentials | Test bind account misconfigured | Error distinguished from user typo; no secrets leaked |
| Unable to read groups | Restrict ACLs on test branch | No broad default permissions granted from missing data |
| One LDAP endpoint down | Fault single target only | Failover consistency and time budget held |
| All endpoints unavailable | Cut all targets in test scope | Logins needing LDAP fail safely |
| LDAP recovers | Remove fault after fixed period | New connections work, load returns to baseline |

TLS faults can be simulated with dedicated test services. Never alter production source certificates to verify rejection behavior.

## 8. Testing Failover Across Multiple LDAP Endpoints

Having multiple endpoints does not automatically yield high-availability federation. Understand which component picks targets: LDAP provider, DNS, load balancer, or external infrastructure.

### 8.1. Questions to Answer

- Which errors trigger failover: connection failure, timeouts, or LDAP operation errors?
- How long until a healthy endpoint is tried?
- Are TLS and hostname checks properly enforced across every endpoint?
- Does the bind account hold equivalent permissions across replicas?
- Do replicas share identical group data, account status, and lockout policies?
- When the old endpoint recovers, how is it re-entered into service?
- Does the pool keep holding dead connections or pinning to the old endpoint?

Do not treat a user's wrong-password error as a reason to try every replica until one accepts it. Under replication lag, that can accept stale credentials and multiply failed bind counts toward account lockout.

### 8.2. Account for Replica Data State

A backup endpoint may pass TCP and TLS health checks while missing recent updates. Failover can roll profiles or permissions backward if replication lag bounds are unmanaged.

Tests must include a controlled source change, confirming when each endpoint sees it, then observing Keycloak across failover. Do not check solely that a token was eventually issued.

## 9. Checking Permissions When LDAP Results Are Missing or Incomplete

In many systems, LDAP supplies groups or attributes mapped to roles. A search timeout or ACL error is not equivalent to a valid empty group list.

Dangerous example:

```text
Failed to read department
  → Application applies default department
  → Default department holds broader permissions than intended
```

Or:

```text
Only partial groups read
  → System fails to distinguish missing data from complete results
  → Access decisions deviate from designed policy
```

Confirm how the provider, mappers, and applications handle permission read failures. Desired behavior may be refusing to issue sensitive permission claims or blocking sensitive actions when valid permission evidence is incomplete. The key is having explicit, tested policy rather than accidentally granting broad permissions due to absent attributes.

If the system accepts stale permission data for a bounded window, document the window, where data is held, and how staleness beyond the limit is detected. That must be an intentional security decision, not an accidental side effect of caching.

## 10. Observe the Right Layer Instead of Just HTTP Status

A login page can return HTTP success at transport level while displaying an authentication error. Conversely, a user with SSO can receive a token while LDAP is down because the current flow requires no fresh LDAP auth step.

Collect at minimum:

| Observation Category | Useful Details |
|---|---|
| Flow outcome | True auth success or failure; not just page HTTP code |
| Latency | Median, p95, p99, and worst-case failure time within test window |
| Load | Arrival rate, queued flows, completed requests |
| LDAP | Connections, binds, searches, timeouts, and errors per measurement capabilities |
| Keycloak | Resources, provider errors, handling node, and sync jobs |
| Permissions | Test groups, roles, or claims and API behavior |
| Recovery | When fault cleared, first success, when load stabilized |

Exact metric names depend on version and monitoring stack. Do not rely on assumed metric names if your environment omits them; supplement with measurements at test proxies or directory servers.

### 10.1. Distinguish System Errors from Invalid Credentials

User-facing messages must avoid leaking whether an account exists. However, internal logs and observability must let operations distinguish:

```text
Unable to reach source
Certificate untrusted
Bind account misconfigured
Required data unreadable
User supplied invalid credentials
```

Never log passwords, bind secrets, cookies, or full tokens to achieve this. Use correlation IDs, operation types, and sensitivity-controlled endpoint info.

### 10.2. Health Checks Do Not Replace Federation Testing

A Keycloak instance may report HTTP ready while one realm's LDAP source is failing. Verify the scope of health and readiness probes; never assume they test every provider and auth path.

Periodic synthetic checks can validate federation paths using a tightly scoped test account. Pick a sensible cadence, avoid lockouts, and avoid reusing test secrets across many environments.

Nor should you blindly wire a transiently failing LDAP dependency into liveness probes. Mass-restarting Keycloak instances cannot fix a broken external source and wipes caches or creates startup thundering herds.

## 11. Load Testing Under Degraded LDAP

### 11.1. Ramp Load in Stages

A usable sequence:

1. Measure baseline at low load.
2. Measure normal load without faults.
3. Hold load steady and inject slight latency.
4. Step up latency or error rate within defined bounds.
5. Clear the fault while sustaining load.
6. Measure time to return to steady state.

Do not change load, cache policy, timeouts, and node count simultaneously. Changing multiple variables at once obscures what caused observed behavior.

### 11.2. Watch Warm Cache vs. Cold Cache

Run at least two variants:

- **Warm cache:** pre-accessed user set reflecting steady-state operation.
- **Cold cache:** fresh nodes or unaccessed users reflecting startup, scaling, or cache-eviction events.

Clearing caches impacts source load and is not a harmless step. Only do it when tests require cold conditions and scope it carefully.

### 11.3. Do Not Let Load Tools Mask Incidents

A load tool that sends the next request only after the previous finishes naturally throttles arrival rate when LDAP slows down. Graphs look stable while failing to simulate users arriving at normal rates.

Choose open-loop or appropriate load models matching the question being tested, and record actual attempted rate, queued tasks, and dropped/incomplete requests. Never report only average latency of successful requests.

## 12. Retries Must Have Bounds and Justification

Retries can survive brief blips, yet against an overloaded source, every retry adds more load.

Assess retries across every layer:

```text
User clicks again
+ Application or SDK retries
+ Reverse proxy if policy enabled
+ Provider or connection component
+ LDAP endpoint failover mechanism
```

These layers can multiply load rather than adding a small amount. Never assume Keycloak includes a built-in circuit breaker for every LDAP provider; if your architecture includes one, verify its actual scope and behavior.

Only retry likely transient errors on appropriate operations, bounded by attempt count and time budget. For writes or credential updates, also handle the possibility an operation succeeded at the source while the reply was lost.

Never retry indefinitely on bad credentials, invalid certificates, or missing LDAP permissions. Those require fixing root causes; retrying causes lockouts, masks misconfigurations, and inflates load.

## 13. Verify Recovery—Don't Stop at Failure Behavior

After LDAP returns to service, confirm:

- New connections open or valid connections are reused cleanly.
- Broken connections do not keep causing lingering errors.
- Queued tasks drain and resource usage returns to normal.
- Both new and imported users succeed properly.
- Keycloak nodes behave consistently.
- Failed syncs catch up per schedule or expected procedure.
- No burst of syncs or retries overwhelms the freshly recovered source.
- Claims and permissions do not retain data stale beyond approved policy.

Do not treat "the first login succeeded" as full recovery. Broken nodes, backlogged queues, or failing background jobs may still exist.

### 13.1. Distinguish Technical Recovery from Data Recovery

LDAP reopening ports and accepting binds is technical recovery of the connection path. Changes missed during downtime may still require sync or reconciliation.

For example, a permission group was removed while the source was unreachable. After recovery, confirm Keycloak and applications reflect the removal—not merely that logins work again.

## 14. Test Plan Template

The example below describes a test plan, not a configuration loadable directly into Keycloak:

```yaml
scenario: ldap-search-delay
scope:
  realm: federation-lab
  users: dedicated-test-users
  path: keycloak-test-to-directory-test
baseline:
  load: agreed-normal-arrival-rate
  record:
    - authentication-outcome
    - p95-and-p99-latency
    - ldap-operation-count
    - resource-usage
fault:
  operation: search
  behavior: delay-beyond-configured-read-timeout
assertions:
  - no-authentication-bypass
  - no-privilege-increase-from-missing-data
  - bounded-failure-time
  - bounded-resource-usage
  - no-unbounded-retry
recovery:
  - remove-fault
  - verify-all-keycloak-nodes
  - verify-new-and-imported-users
  - verify-permission-freshness
  - observe-return-to-baseline
```

Before execution, replace qualitative assertions with measurable system thresholds. For example, `bounded-failure-time` must become an acceptable duration, applicable request types, and target compliance percentage.

## 15. Real-World Scenario

A two-instance Keycloak cluster connected to two directory servers. Normal functional tests all passed. When one directory server stopped replying while keeping TCP connections open, p99 login latency spiked and waiting tasks piled up.

Operations discovered:

- LDAP read timeout exceeded the application's login time budget.
- Outer layers timed out first while internal work held resources open for a long duration.
- Periodic sync jobs kept generating load while the source was slow.
- Users holding SSO sessions still reached some clients, causing initial checks to underestimate the incident.

They recalculated timeout budgets, capped load and retries, and tested actual endpoint switching mechanics. They then re-ran tests with unimported accounts, no SSO sessions, and cold caches.

Upon removing the fault, they kept observing until every node handled fresh logins, resources stabilized, and test permissions updated properly. The report recorded both bounded failure time and recovery time rather than noting a single successful login.

## 16. Completion Criteria

A test cycle for slow, failing, or unavailable LDAP must deliver:

- A flow matrix covering fresh logins, SSO, refreshes, and relevant admin actions.
- Separate results for timeouts, TLS errors, credential failures, ACL errors, and partial endpoint outages.
- Evidence of zero authentication bypass or privilege escalation from missing data.
- Verified failure time bounds and resource consumption under load.
- Observed failover behavior alongside data consistency on backup endpoints.
- Results across all relevant nodes for both warm and cold caches.
- Measured technical and data recovery times and conditions.
- Operational procedures distinguishing source failures, config errors, and invalid credentials without leaking secrets.

Once these conditions are verified, an organization knows precisely whom an LDAP outage impacts, for how long, and how. That forms the foundation for operating high-availability federation while upholding authentication and authorization requirements.