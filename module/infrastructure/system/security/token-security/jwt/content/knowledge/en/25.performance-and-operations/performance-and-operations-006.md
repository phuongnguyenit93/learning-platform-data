# Clock Synchronization and Skew Monitoring Across Systems

## 1. Why Does Accurate Time Matter for JWT?

JWTs commonly carry time claims such as `iat`, `nbf`, and `exp`. The issuer creates tokens based on its clock; the Resource Server verifies tokens based on its own clock. If those two clocks drift apart, valid tokens may be rejected prematurely, or expired tokens may remain accepted longer than intended.

In distributed architectures, different hosts, container nodes, cloud regions, and services can observe slightly different times. Small discrepancies are typically handled via a bounded tolerance window (clock skew/leeway). Large or unmonitored drift can cause:

- Newly issued tokens rejected because `nbf` appears in the future.
- Valid tokens rejected early due to fast-running verifier clocks.
- Expired tokens remaining accepted due to slow-running verifier clocks.
- Different services evaluating the same token inconsistently.
- Logs and traces becoming hard to order chronologically.
- Inconsistent behavior across JWTs, TLS certificates, request signatures, TOTP, replay windows, and cache TTLs.

Clock synchronization is part of security operations. Systems need visibility into how trustworthy each node's clock is, detection when sync breaks, and explicit behavior when drift exceeds permitted limits.

This content belongs to the Security - JSON Web Token (JWT) module, Performance and Operations chapter. Its scope is general token security and distributed systems, independent of Java, Spring Security, or any specific platform.

## 2. JWT Time Claims

RFC 7519 defines commonly used time claims:

| Claim | Meaning | Primary Rule |
| --- | --- | --- |
| iat (Issued At) | Timestamp when the token was issued | `NumericDate`; does not by itself expire a token |
| nbf (Not Before) | Timestamp when the token becomes valid | Do not accept prior to this time; small leeway may apply |
| exp (Expiration Time) | Timestamp when the token ceases to be valid | Do not accept at or after expiration; small leeway may apply |

These values use `NumericDate`: seconds since the Unix epoch `1970-01-01T00:00:00Z`, ignoring leap seconds per RFC 7519. Values may be integers or numeric representations consistent with JSON `NumericDate` rules; implementations must agree on precision and handling.

Example:

~~~json
{
  "iss": "https://identity.example.org/",
  "sub": "user-123",
  "aud": "https://api.example.org/invoices",
  "iat": 1893456000,
  "nbf": 1893456000,
  "exp": 1893456900
}
~~~

The example illustrates three epoch-second timestamps. In production systems, timestamps must derive from trusted clocks and be checked per the token profile's policy.

### 2.1. Distinguishing Issuance Time from Expiration

- `iat` indicates issuance time; it does not replace `exp`.
- `nbf` restricts when usage may begin; it is not necessarily creation time.
- `exp` defines when the token is no longer accepted.
- Token duration is often calculated as `exp` minus `iat`, though policy can also restrict maximum age and absolute lifetimes.

Do not assume a token is valid simply because `iat` is recent. Do not treat `iat` as automatically mandatory for all JWTs; the specific profile dictates required claims and semantics.

### 2.2. Time Units and Millisecond Bugs

`NumericDate` uses epoch seconds, whereas many OS and runtime APIs return milliseconds. Passing a millisecond timestamp directly into `exp` inflates the value roughly a thousandfold, making tokens live abnormally long. Dividing by 1,000 twice causes immediate expiration.

Operational rules:

- State units explicitly in every interface and configuration.
- Convert at a single boundary.
- Test against known epoch values.
- Never mix seconds, milliseconds, microseconds, and nanoseconds.
- Never parse JWT timestamps using a local timezone.

### 2.3. Future iat

`iat` is issuance time, not a clock-synchronization mechanism. A Resource Server may enforce a policy rejecting `iat` values too far in the future or tokens exceeding maximum age. This is a profile/application check; do not invent an arbitrary rule and treat it as a universal JWT requirement.

## 3. Wall Clock vs. Monotonic Clock

Operating systems typically provide multiple clocks. Use the right clock for each purpose.

| Clock Type | Characteristics | Use For |
| --- | --- | --- |
| Wall clock / realtime clock | Represents calendar/epoch time; may be adjusted by NTP or admins | `iat`, `nbf`, `exp`, audit timestamps, certificate validity |
| Monotonic clock | Advances steadily with runtime uptime, never jumps backward on wall-clock adjustments | Timeouts, durations, latency, retry intervals, elapsed time |
| Process/runtime clock | Time API exposed by a runtime; platform-dependent semantics | Use only after verifying which underlying clock it wraps |

JWT `NumericDate` is absolute epoch time and must be compared against a synchronized wall clock. Never use a monotonic clock directly to compare `exp` because monotonic clocks lack a Unix epoch reference comparable to tokens.

Conversely, never use a wall clock to measure timeouts or processing durations if the clock can jump forward or backward. For instance, timing a request via two wall-clock reads can yield negative or spiked durations when NTP adjusts the clock. Monotonic clocks provide stable elapsed-time measurements.

### 3.1. Wall Clocks Can Jump

When a system detects large clock drift, the time daemon can:

- **Slew:** gradually adjust clock rate over an interval to converge smoothly, avoiding time jumps.
- **Step:** reset the wall clock to the new time in a single jump.

Stepping can move timestamps forward or backward. If the clock steps backward substantially, a verifier may evaluate an expired token as still valid. If it steps forward sharply, fresh tokens may appear expired or `nbf` may appear satisfied earlier than reality.

Therefore, monitor both offset and clock-step events. For high-stability environments, synchronization configurations should prefer controlled slewing and restrict stepping to evaluated procedures.

### 3.2. Never Use Timezones to Fix Clock Skew

JWT `NumericDate` is epoch time, not local time. Timezones, daylight saving time (DST), and display formats affect only presentation, and must never be used to offset clock skew between hosts.

Store timestamps in UTC/epoch; convert to local timezones only at presentation or reporting layers. If two nodes operate in different timezones yet share accurate epoch clocks, they still evaluate `exp` identically.

## 4. What Is Clock Skew and How Is It Measured?

Clock skew is the time difference between two clocks. Define the sign convention clearly to avoid misreading metrics:

~~~text
offset(A, B) = clock_A - clock_B
~~~

If offset is positive, clock A is ahead of clock B under this convention. If negative, clock A is behind clock B.

In operations, distinguish:

- **Offset:** estimated difference relative to a reference time source.
- **Delay/round-trip delay:** round-trip communication time with the time server.
- **Jitter:** variance in measurements or offsets over time, as defined by the tool.
- **Root dispersion/error bound:** estimated accumulated error bound relative to the reference source.
- **Drift:** rate at which hardware clock diverges from reference time when uncorrected.
- **Stratum:** tier in the NTP hierarchy indicating logical distance from the reference source; lower stratum does not automatically guarantee greater accuracy in every scenario.

Do not monitor solely a "synchronized" boolean. A node can report synchronized while its offset, dispersion, or jitter still exceeds the application's operational budget.

### 4.1. Comparing Clocks Across Nodes

For JWT, two comparisons matter:

1. Issuer clocks compared against Resource Server clocks.
2. Resource Server clocks compared against each other.

If both issuer and verifier drift in the same direction, `exp`/`nbf` checks might appear consistent in some cases. If services drift differently, the same token can be accepted on one node and rejected on another.

Do not measure each node only against a time server. Also monitor skew across nodes within the same trust domain and across deployment regions.

## 5. Time Synchronization with NTP

Network Time Protocol (NTP) synchronizes machine clocks against one or more time sources. NTP typically suits standard servers, VMs, container hosts, and service fleets.

An NTP exchange uses four timestamps:

- t1: client sends request.
- t2: server receives request.
- t3: server sends response.
- t4: client receives response.

Basic model estimates for offset and round-trip delay:

~~~text
offset = ((t2 - t1) + (t3 - t4)) / 2
delay  = (t4 - t1) - (t3 - t2)
~~~

This estimate assumes symmetric path delays. If outbound and return paths are asymmetric, the estimated offset can be skewed. Using multiple measurements and multiple sources helps detect anomalies.

### 5.1. Time Sources and Redundancy

Operational design should:

- Use time sources approved by the organization or cloud provider.
- Maintain multiple independent sources per NTP best practices.
- Avoid single-server dependencies where high availability is required.
- Monitor peer reachability, offset, delay, jitter, dispersion, and sync state.
- Restrict NTP access and configure firewalls properly.
- Choose reference sources with suitable network proximity and quality.

Do not add dozens of untrusted public NTP servers just to raise peer count. Untrustworthy sources can introduce skew or complicate source selection.

### 5.2. NTP and Protecting Time Sources

Unauthenticated NTP can be spoofed or manipulated if an attacker controls the network path or time server. In high-assurance environments, consider Network Time Security (NTS) per RFC 8915 to authenticate and protect NTP exchanges.

NTS establishes keys via TLS and authenticates NTP packets appropriately. Adopting NTS does not eliminate the need to monitor time source health, latency, offset, and availability.

### 5.3. NTP Does Not Guarantee Identical Time Across All Nodes

Networks experience latency, jitter, packet loss, CPU contention, and hardware drift. A realistic goal is keeping errors within a defined budget, not expecting identical absolute timestamps on every node.

The error budget must remain smaller than the configured leeway while leaving headroom for other error sources.

## 6. When Is PTP Needed?

Precision Time Protocol (PTP, IEEE 1588) can achieve higher accuracy than NTP on properly engineered networks, particularly with hardware timestamping and supporting network gear.

PTP is typically considered for:

- Trading or telemetry systems needing strict event ordering.
- Telecommunications and industrial infrastructure.
- Multi-host systems requiring ultra-tight synchronization.
- Environments demanding microsecond-level or finer timestamp accuracy.

Not every JWT application needs PTP. For most web APIs and minute-scale token lifetimes, properly configured and monitored NTP suffices. The choice depends on latency requirements, accuracy targets, infrastructure, and operational cost.

## 7. Impact of Clock Skew on exp, nbf, and iat

Suppose issuer and verifier have differing clocks:

| Scenario | Typical Impact |
| --- | --- |
| Issuer ahead of verifier | `iat`/`nbf` may look like future timestamps; new tokens may be rejected |
| Issuer behind verifier | `exp` computed on issuer clock; verifier may expire tokens earlier than issuer intended |
| Verifier ahead | May reject tokens early at `exp`; may also treat `nbf` as reached prematurely |
| Verifier behind | May keep accepting tokens past true `exp`; `nbf` also shifts |
| Verifiers skewed relative to each other | Same token may succeed on one node and fail on another |

Exact behavior depends on the sign and magnitude of each offset, how the issuer calculates `exp`, leeway, and verifier policy. Test with simulated clocks instead of reasoning from a single node.

### 7.1. Example of Early Token Rejection

An issuer creates a token with `nbf` at 12:00:00 UTC. A verifier's clock is 45 seconds fast and reads 12:00:45. For `nbf`, that verifier may accept earlier than expected. Conversely, if the verifier's clock is 45 seconds slow, it sees a time prior to 12:00:00 and rejects the fresh token.

Key point: phrases like "clock is fast/slow" must always specify which party. A verifier clock lagging behind the issuer is a common cause of `nbf` rejections.

### 7.2. Example of Overdue Token Acceptance

An issuer issues a token expiring at 12:05:00 UTC. If a verifier lags by 40 seconds, when real time reaches 12:05:20, the verifier still reads 12:04:40 and accepts the token.

This shows why clock skew is not merely an availability issue. It can also extend the usable window of bearer tokens.

## 8. Designing Bounded Leeway / Clock Tolerance

RFC 7519 permits a small leeway when evaluating `exp` and `nbf` to absorb inter-system clock differences. Leeway does not replace time synchronization and must not be set overly wide.

For a policy with leeway L:

~~~text
reject if now >= exp + L
reject if now + L < nbf
~~~

These two conditions illustrate applying tolerance to `exp` and `nbf`. Boundary semantics, numeric precision, and rules must align across implementations. Never apply leeway to bypass issuer, audience, signature, or other constraints.

### 8.1. Larger Leeway Widens the Acceptance Window

If a token has a 120-second TTL and the system allows 60 seconds of leeway, the tolerance becomes a substantial fraction of token lifetime, undermining short TTLs.

Leeway should be:

- Grounded in measured offsets between issuers and verifiers.
- Controlledly larger than expected operational drift.
- Much smaller than token lifetime.
- Configured uniformly across Resource Servers sharing a profile.
- Bounded by a maximum with alerts when offsets approach the bound.
- Never automatically widened indefinitely when NTP loses sync.

### 8.2. Example Skew Budget

Suppose a system sets:

| Component | Illustrative Value |
| --- | ---: |
| JWT leeway | 60 seconds |
| Node offset warning | 5 seconds |
| Critical alert | 20 seconds |
| Threshold to stop accepting new tokens or enter protective mode | 40 seconds |

These values illustrate building a safety margin—never treat them as universal defaults. Every system must size budgets based on token lifetime, security requirements, NTP error bounds, latency, geographic footprint, and outage tolerance.

### 8.3. Never Use Leeway to Hide Clock Errors

If offsets routinely exceed 30 seconds, bumping leeway to 2 minutes might quiet user errors while masking infrastructure failures and extending token acceptance windows. Fix time synchronization, investigate unhealthy nodes, and keep leeway within approved bounds.

## 9. Validating iat, Maximum Age, and Token Lifetime

`iat` is commonly used to assess token age or support auditing. Applications may enforce:

- Rejecting `iat` too far in the future relative to current clock.
- Capping token age via maximum age.
- Requiring `exp` after `iat`.
- Enforcing maximum TTL per token profile.
- Rejecting `NumericDate` values of invalid type or unreasonable range.

Example policy:

~~~text
require exp exists
require exp > iat
require exp - iat <= configuredMaximumLifetime
require iat <= now + allowedFutureSkew
require now < exp + expirationLeeway
~~~

This is an illustrative policy; not every JWT mandates `iat` or `exp`. The token profile dictates required claims and rules. Never deem a token valid solely because `exp` is in the future when issuer/audience/profile checks fail.

### 9.1. Issuance Timestamps Must Come from a Unified Source

If multiple issuers or instances mint tokens, ensure:

- All nodes use managed time sources.
- Clock health is verified before minting tokens if required by business policy.
- Token lifetimes are computed under a single policy.
- Client timestamps are never used to set `iat` or `exp`.
- Issuer instance and issuance timestamp are traceable via safe audit metadata.

Do not embed sensitive internal host or infrastructure details in claims solely for debugging. Use log correlation IDs and appropriate metrics.

## 10. Time Synchronization in Containers, VMs, and Cloud

### 10.1. Containers

Containers typically share the host kernel's clock. NTP is managed on the node/host; do not run an independent time daemon inside every container unless the platform explicitly designs for it.

If multiple containers on the same host share incorrect timestamps, inspect the host clock. If only one node drifts, inspect its time daemon and hypervisor configuration.

### 10.2. Virtual Machines

VMs can experience drift from:

- Host overload or CPU starvation.
- VM suspend/resume or snapshot/restore.
- Inconsistency between guest clock and hypervisor sync.
- Conflicting concurrent adjustments from guest NTP and hypervisor time sync.

Pick one supported sync model and avoid having multiple independent mechanisms fight over the same clock without policy.

### 10.3. Kubernetes and Orchestration

Workloads on the same node share that node's clock. Monitor every node, not just a sample pod. Rescheduling a pod onto another node can surface sync defects that previously stayed hidden.

In multi-cluster or multi-region setups, check:

- Skew across node pools.
- Skew across regions.
- Differing NTP sources.
- Divergent leeway policies across services.
- Clock health of control plane and data plane if involved in auth decisions.

### 10.4. Cloud Time Services

Cloud providers may offer time services or specific configuration guides. Use platform-supported time sources, while still monitoring offsets and sync state from within workloads. Never assume "running in the cloud" guarantees every instance stays perfectly synced.

## 11. Monitoring Clock Health

Checking only that the NTP daemon is running is insufficient. Monitor time quality and resilience.

### 11.1. Metrics to Collect

| Metric | Meaning | Detects |
| --- | --- | --- |
| Clock offset | Difference from reference source | Fast/slow node |
| Absolute offset | Unsigned magnitude of drift | Comparison against skew budget |
| Root dispersion/error bound | Estimated time error bound | Poor reference source or prolonged holdover |
| NTP peer reachability | Ability to reach peers | Lost time sources |
| NTP stratum | Tier in hierarchy | Source topology changes |
| Delay | Exchange latency | Network anomalies |
| Jitter | Measurement variance | Clock/network instability |
| Sync state | Synchronized, holdover, or unsynchronized | Trust state |
| Clock step events | Count of wall-clock jumps | Abnormally large adjustments |
| Drift rate | Uncorrected drift rate over time | Hardware or config issues |
| Last successful sync | Time of latest successful sync | Disconnection from time source |

Exact metric names depend on the NTP daemon, OS, or cloud monitoring agent. Standardize names and units across observability tools.

### 11.2. Tracking by Node and Trust Domain

Dashboards should display:

- Current offset per node.
- Min/max offsets per cluster and region.
- Offset distribution between issuers and Resource Servers.
- Count of unsynchronized nodes.
- Age since last successful sync.
- Clock step events.
- JWT failures caused by `exp`/`nbf` or `iat` policies.
- Error rates broken down by node, issuer, audience, and token profile.

Never place raw JWTs in metric labels. Use low-cardinality labels like service, region, node pool, and error category.

### 11.3. Synthetic Validation

Run periodic synthetic checks:

1. A test issuer creates a token with a canonical timestamp.
2. Test verifiers across multiple nodes verify the token.
3. Record time discrepancies and `exp`/`nbf` outcomes.
4. Compare results across nodes.
5. Alert if the same token yields divergent outcomes outside policy.

Synthetic tokens must use test keys and test audiences, never real user credentials or production privileges.

## 12. Setting Alerts and Time SLOs

Define the skew budget jointly across operations, security, and service owners.

### 12.1. Alert Thresholds

States can be categorized as:

- **Healthy:** offset below warning threshold, stable time sources.
- **Degraded:** rising offset, elevated jitter, lost peers, or growing dispersion.
- **Critical:** offset approaching leeway or exceeding approved limits.
- **Unsynchronized:** no reliable time source or error bound exceeds policy.

Alerts should evaluate both offset magnitude and sustained duration. A few-millisecond spike differs from steady drift over several minutes. Short token lifetimes demand tighter thresholds.

### 12.2. SLOs Tied to Token Authentication

Example operational SLOs:

- Share of nodes with absolute offset under threshold X.
- Maximum duration a node may remain in holdover.
- Rate of requests rejected by clock-related validation.
- Time to detect and remediate a skewed node.
- Consistency of validation outcomes across replicas.

Do not monitor API availability alone. An API can keep returning responses while accepting expired tokens due to a slow clock—that is a security correctness failure, not merely uptime.

### 12.3. Alerts Must Not Rely Solely on JWT Error Rates

A wave of `nbf` failures can stem from an ahead issuer clock or a lagging verifier clock. A wave of `exp` failures can stem from an ahead verifier or a changed token lifetime policy. Combining clock offset metrics with error categories pinpoints root causes much faster.

## 13. Runbook for Clock Drift

When an alert crosses thresholds, follow a consistent runbook:

1. Identify affected nodes, regions, services, and start time.
2. Inspect sync state, offset, dispersion, jitter, and peer reachability.
3. Compare against time sources and healthy peer nodes.
4. Review recent changes: reboots, VM migrations, snapshot restores, NTP config, firewalls, or network routes.
5. Check whether clock steps or sync-source loss occurred.
6. Evaluate token validation errors by issuer, audience, and node.
7. Determine whether any node is accepting overdue tokens or rejecting fresh tokens.
8. Isolate or drain nodes from traffic if clock health breaches security thresholds.
9. Restore trusted time sources and allow clocks to stabilize per policy.
10. Re-run synthetic validation and verify before returning nodes to service.
11. Document root cause, exposure window, and potentially impacted tokens/sessions.

Do not just restart the service to "fix the time." When the host clock is wrong, restarting the application solves nothing and lets errors recur.

### 13.1. When Time Sources Are Unavailable

If NTP connectivity drops:

- Operate in holdover strictly within approved error bounds and duration.
- Alert immediately as estimated error approaches the skew budget.
- Never widen leeway automatically to mask sync loss.
- When time cannot be trusted for sensitive operations, apply conservative failure policies.
- Restore independent time sources and verify clocks before resuming traffic.

Fail-closed vs. bounded degraded mode depends on risk and architecture. Decide in advance rather than letting services improvise inconsistently.

### 13.2. Detecting Backward Clock Jumps

Backward jumps complicate `exp`/`iat` evaluation and logs. You can compare wall-clock deltas against monotonic elapsed time to spot unexpected steps.

Illustrative logic:

~~~text
wall_delta = wall_now - wall_previous
mono_delta = monotonic_now - monotonic_previous
unexpected_jump = wall_delta - mono_delta

if abs(unexpected_jump) > configuredStepThreshold:
    mark_clock_health_degraded()
    emit_clock_step_event()
~~~

This is an illustrative local check, not a time synchronization mechanism. Never use it instead of NTP, and never assume a node detecting a step knows the true time. Correlate against trusted reference sources.

## 14. Controlled Clock Skew Testing

Do not wait for production drift to test behavior. Build test clocks or simulated environments to verify edge-time handling.

### 14.1. JWT Test Cases

| Test Case | Issuer Clock | Verifier Clock | Expected Result |
| --- | --- | --- | --- |
| Valid token | Synced | Synced | Accept |
| `nbf` slightly future within leeway | Synced | Small skew | Handle per leeway |
| `nbf` beyond leeway | Synced | Large skew | Reject |
| `exp` just passed within leeway | Synced | Small skew | Handle per leeway policy |
| `exp` beyond leeway | Synced | Large skew | Reject |
| `iat` far in future | Issuer clock fast | Normal verifier | Reject if profile policy bounds future `iat` |
| `exp` less than or equal to `iat` | Any | Any | Reject per token profile |
| TTL exceeds maximum lifetime | Any | Any | Reject per policy |
| Milliseconds instead of seconds | Any | Any | Detect unit mismatch |
| Fractional `NumericDate` | Synced | Synced | Handle consistently per supported precision |
| Clock rollback | Synced then stepped back | Verifier stepped back | Clock health degraded; apply protective policy |
| Unsynced node | Time source lost | Verifier holdover | Behave per error bound and failure policy |

### 14.2. Multi-Replica Testing

Issue the same test token to all replicas:

- All nodes with healthy clocks must return consistent decisions.
- If one node drifts, tests must pinpoint it via metrics and logs.
- Out-of-bounds nodes must stop serving tokens per policy.
- Once clocks recover, decisions must converge again.

### 14.3. Chaos and Fault Injection

In isolated test environments, simulate:

- NTP server disconnect.
- A peer returning bogus time.
- Increased network delay/jitter.
- VM suspend/resume.
- Node reboot booting with wrong clock.
- Time source failover to backup peer.
- Forward and backward clock steps.
- One region drifting from another.
- NTS certificate or key-establishment failure.

Never alter production clocks with test commands. Fault injection requires strict blast-radius limits and recovery plans.

## 15. Time in Logs, Traces, and Audits

JWT validation needs accurate timestamps, and observability also needs reliable time to reconstruct events.

Distinguish:

- **event_time:** when the event occurred per the source's clock.
- **observed_at/ingested_at:** when the collector or telemetry system received the event.
- **monotonic duration:** elapsed interval measured within one process or node.

If a node lags by 30 seconds, its logs may appear chronologically prior to real events on other nodes. Never infer causality solely from wall-clock timestamps. Use correlation IDs, trace/span relationships, sequence numbers, or causal metadata where needed.

### 15.1. Standardizing Timestamps

- Use UTC and a uniform format like RFC 3339 for logs.
- Include explicit timezone or `Z` suffix.
- Keep precision consistent across collectors.
- Never mix local timestamps with UTC.
- Never trust client-supplied timestamps as authoritative audit time.
- Retain both event time and ingestion time for investigations.

## 16. Other Systems That Depend on Clocks

Clock skew impacts more than JWTs:

| Component | Risk Under Clock Skew |
| --- | --- |
| TLS certificate validation | Certificates may appear not yet valid or prematurely expired |
| Signed HTTP requests | Timestamps fall outside acceptance windows |
| DPoP proofs | `iat` too old/too far in future or mismatched nonce windows |
| TOTP | Valid verification codes rejected or acceptance windows widened |
| Replay detection | Timestamp windows diverge across nodes |
| Cache TTLs | Data expires early or persists longer than intended |
| Distributed locks/leases | Leases appear to expire at inconsistent times |
| Certificate/key rotation | Nodes switch keys out of sync |
| Audit/log correlation | Event ordering becomes distorted |

Accordingly, run time synchronization as a shared infrastructure service with clear owners, SLOs, alerts, and runbooks.

## 17. Token Time Validation Pseudocode

~~~text
function validateTokenTime(claims, clock, policy):
    now = clock.wallClockEpochSeconds()

    require claims.exp exists if policy.requiresExpiration
    require numericDateIsValid(claims.exp) when present
    require numericDateIsValid(claims.nbf) when present
    require numericDateIsValid(claims.iat) when present

    if claims.nbf exists:
        require now + policy.leewaySeconds >= claims.nbf

    if claims.exp exists:
        require now < claims.exp + policy.leewaySeconds

    if claims.iat exists:
        require claims.iat <= now + policy.allowedFutureIatSeconds
        if policy.maximumTokenAgeSeconds exists:
            require now - claims.iat <= policy.maximumTokenAgeSeconds

    if claims.exp and claims.iat exist:
        require claims.exp > claims.iat
        if policy.maximumLifetimeSeconds exists:
            require claims.exp - claims.iat <= policy.maximumLifetimeSeconds

    return VALID
~~~

This pseudocode is illustrative. Policy must define required claims per profile, boundary behavior, numeric precision, and leeway. Never reuse the wall-clock function to time network timeouts; timeouts and durations must use monotonic clocks.

## 18. Common Operational Errors

| Error | Consequence | Prevention |
| --- | --- | --- |
| Unsynchronized clocks between issuer and verifier | Valid tokens rejected or expired tokens accepted | NTP/NTS and offset monitoring |
| Checking only that NTP daemon is running | Misses high offset/dispersion | Monitor actual clock health |
| Overly wide leeway | Extends token acceptance window | Small, budgeted, alerted leeway |
| Widening leeway to fix infrastructure drift | Masks unsynced nodes | Fix time sources and isolate bad nodes |
| Using local timezone for `NumericDate` | Incorrect `exp`/`nbf` across DST or timezone mismatches | Use epoch/UTC |
| Using milliseconds instead of seconds | Tokens live far too long or expire immediately | Enforce unit checks and test vectors |
| Using wall clock to time timeouts | Negative or jumping durations | Monotonic clocks |
| Ignoring clock steps | Clock rollbacks can extend token acceptance | Monitor steps and clock health |
| Containers running conflicting time daemons | Competing clock adjustments | Manage clocks at host/node per platform |
| Single NTP peer | Sync lost if that peer fails | Managed redundant sources |
| Trusting unauthenticated NTP under strict threat models | Susceptible to time spoofing | Consider NTS and network protections |
| Relying solely on log timestamps | Misordered event sequences | Correlation IDs, traces, and ingestion time |
| Divergent leeway across services | Same token yields inconsistent results | Unified policy and cross-service testing |

## 19. Design and Operations Checklist

1. [ ] Issuers, Resource Servers, and related nodes use managed time sources.
2. [ ] Multiple redundant time sources configured with peer reachability monitoring.
3. [ ] Measuring offset, dispersion/error bound, jitter, delay, stratum, and sync state.
4. [ ] Metrics collected per node, cluster, and region.
5. [ ] NTS enabled when the threat model requires time-source authentication.
6. [ ] Wall clock clearly designated for `NumericDate` and monotonic clock for durations/timeouts.
7. [ ] All JWT timestamps use `NumericDate` in epoch seconds; no millisecond confusion.
8. [ ] Log timestamps normalized to UTC; timezones never used to offset skew.
9. [ ] Leeway is small, bounded, uniform per token profile, and grounded in measured drift.
10. [ ] Skew budget is significantly smaller than leeway and token lifetime.
11. [ ] `exp`, `nbf`, `iat`, and maximum lifetime validated per profile.
12. [ ] Alerts trigger when offset approaches leeway or nodes lose sync.
13. [ ] Clock step and clock rollback detection enabled.
14. [ ] Containers/VMs/cloud instances follow non-conflicting sync models.
15. [ ] Runbook ready to isolate drifting nodes and restore time sources.
16. [ ] Bounded holdover/failure policy defined for NTP loss; leeway never widened automatically.
17. [ ] Synthetic validation verifies consistent outcomes across verifiers.
18. [ ] Tests cover clock skew, `exp`/`nbf` boundaries, future `iat`, milliseconds, and rollbacks.
19. [ ] Chaos tests cover NTP outages, bad peers, VM suspend/resume, and regional skew.
20. [ ] Audits/logs record event time, ingestion time, and correlation metadata.

## 20. Related Standards

- **RFC 7519 — JSON Web Token (JWT):** `NumericDate` and claims `iat`, `nbf`, `exp`; small leeway rules for `exp`/`nbf`.
- **RFC 5905 — Network Time Protocol Version 4 (NTPv4):** time synchronization protocol and offset/delay/dispersion terminology.
- **RFC 8633 — Network Time Protocol Best Current Practices:** recommendations for secure and stable NTP operations.
- **RFC 8915 — Network Time Security for the Network Time Protocol:** authentication and integrity protection for NTP exchanges.
- **RFC 3339 — Date and Time on the Internet: Timestamps:** Internet timestamp format suitable for normalizing logs.
- **IEEE 1588 — Precision Time Protocol (PTP):** high-precision time synchronization on supporting infrastructure.

**Principle to remember:** JWT uses absolute epoch time to evaluate `exp`, `nbf`, and `iat`; therefore issuers and verifiers require synchronized, monitored clocks. Use wall clocks for timestamps, monotonic clocks for durations, small budgeted leeway, and alerts/runbooks when nodes drift out of sync. Never use wide leeway to mask infrastructure time failures.
