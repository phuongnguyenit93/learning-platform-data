# Renewal Requests and Server-Granted Duration in Spring Vault

In a Java application using **Spring Vault** (for example, `VaultTemplate`) to access **HashiCorp Vault**, an application might receive a dynamic secret with a 30-minute lease and then request a 60-minute renewal. That **does not mean Vault will grant exactly 60 minutes**. The server evaluates the token/lease type, TTL limits, auth method or secret engine policies, and credential status before deciding. The renewal response is the source of truth for the **actual granted duration**.

This lesson belongs to the **Lease Lifecycle** chapter and dives deep into how to read renewal requests and Vault results, distinguish the lifecycle of a **Vault client token** from a **dynamic secret lease**, integrate renewal mechanisms into Spring Vault, and handle monitoring and testing. The examples are set in the context of a Java application authenticating via workload identity, reading KV secrets, obtaining dynamic Database passwords, and using Transit encryption and PKI under least-privilege policies.

## 1. Objectives and Key Concepts to Distinguish

After this lesson, you will be able to:

1. Explain the differences between **initial TTL**, **requested `increment`**, **granted `lease_duration`**, **remaining TTL**, and **maximum lifetime limit**.
2. Distinguish Vault token renewal from renewal of a lease issued by a secret engine.
3. Use the Vault CLI/API to read renewal responses and schedule renewals based on what the server returns.
4. Detect leases that are non-renewable, revoked, expired, or hitting the max TTL limit.
5. Apply `SecretLeaseContainer` appropriately in Spring Vault and test timeouts, renewal failures, and `ApplicationContext` shutdown.

| Term | Explanation | Verification Source |
| --- | --- | --- |
| **Initial TTL** | Lifetime granted when creating the token/secret. | `lease_duration` field at issuance or lookup. |
| **Requested increment** | Duration the client wants when calling the renew API, e.g., `increment=1h`. | Request sent by the client; **not a guarantee from Vault**. |
| **Granted duration** | Duration Vault actually allows after renewal. | `lease_duration` in the renewal response, or `ttl` on lookup. |
| **Remaining TTL** | Remaining time calculated at the time of observation; decreases over time. | `ttl` from the lookup API or approximated from the response and clock. |
| **Renewable** | Whether the lease/token can request renewal while conditions still allow. | `renewable` on the token/lease; `true` does not guarantee every renewal will be accepted. |
| **Maximum TTL / lease limit** | Limit enforced by Vault and the backend per specific policies. | System, mount, role/engine configuration, and observed results. |
| **Lease ID** | Lease identifier for a dynamic secret, used in lookup/renew/revoke APIs. | `lease_id` from the engine response; not a Vault token. |

**Key takeaway:** receiving `renewable: true` does not mean infinite renewal; sending `increment=3600` does not mean the new TTL equals 3,600 seconds; an HTTP 200 from renew also does not tell you the secret can be used for another 3,600 seconds unless you read the response.

## 2. How a Lease Acts as a Conditional Contract

~~~mermaid
stateDiagram-v2
    [*] --> Issued: Engine issues secret + lease_id + TTL
    Issued --> Active: Consumer receives secret
    Active --> RenewalRequested: Client calls renew(increment)
    RenewalRequested --> Active: Vault approves and returns granted TTL
    RenewalRequested --> RenewalRejected: Vault rejects / timeout / non-renewable
    RenewalRejected --> Active: Lease still valid (if not revoked/expired)
    Active --> Expired: Reaches expiration time
    Active --> Revoked: Explicit revoke / cascading revoke
    RenewalRejected --> Expired: Not renewed before expiry
    Expired --> [*]
    Revoked --> [*]
~~~

With a single API call, the application only asks Vault to **evaluate a renewal**. The final decision lies with the server and the secret engine. You must observe the **HTTP status code**, the **response body**, the **timestamp when the response was received**, and the **actual state of the credential on the target system**.

With the Database secrets engine, Vault can generate temporary usernames/passwords with a lease; upon expiration or revocation, the engine performs revocation actions according to the backend configuration. With KV v2, reading a regular static secret **does not create a renewable dynamic lease**. With Transit, encrypt/decrypt operations do not automatically generate a secret lease like Database credentials. With PKI, certificate TTL and validity must be checked separately—renewing a token does not renew an already issued certificate.

## 3. The Server Response Determines the Remaining Duration

Suppose Vault issues a dynamic database credential at 10:00:

~~~json
{
  "lease_id": "database/creds/orders-read/<redacted-id>",
  "lease_duration": 1800,
  "renewable": true
}
~~~

This is an **illustrative metadata excerpt**, not the full response. `lease_duration: 1800` indicates an initial TTL of **1,800 seconds (30 minutes)** at issuance time; the full response may also contain a username/password that must be protected.

At 10:15, the application requests a renewal with `increment=3600` (1 hour). Vault checks the actual limits and approves:

~~~json
{
  "lease_id": "database/creds/orders-read/<redacted-id>",
  "lease_duration": 600,
  "renewable": true
}
~~~

**What must be recorded:** after this renewal, the granted duration is **600 seconds (10 minutes)**, even though the client requested 3,600 seconds. If the response arrives at 10:15:02, the estimated expiration time is **10:25:02**, with a buffer needed for latency and measurement error; you must **not** record 11:15 or treat this as 60 minutes added to the old deadline.

The example above only illustrates the difference between a request and an approval. You cannot deduce the exact capping algorithm from two numbers alone: the cause could be maximum TTL, lifetime measured from issuance, backend lease rules, token/role limits, or mount configuration. To know why Vault only granted 600 seconds, inspect the corresponding metadata and configuration on the real system.

### Distinguishing Three Timestamps

| Milestone | Example Value | Meaning |
| --- | --- | --- |
| T0 – initial issuance | 10:00, granted TTL = 1,800 s | Reference point for initial scheduling. |
| T1 – renew sent | 10:15, requested increment = 3,600 s | What the application wants; does not indicate the outcome. |
| T2 – renew response received | 10:15:02, granted TTL = 600 s | Use the new TTL and response receipt time to compute expiry and the next renewal schedule. |

If the renew request **times out**, the client does not know whether Vault processed the request or not. Do not assume it completely succeeded or failed; perform a controlled lookup (if still permitted), handle according to server state, and avoid aggressive retries.

## 4. Why Does Vault Grant a Shorter Duration Than Requested?

Vault has multiple layers of constraints; depending on the token/secret type and configuration version, the specific limiting layer may vary.

| Limit/Condition | Impact on Renew | Inspection Suggestion |
| --- | --- | --- |
| **Vault system max TTL** | Sets a system-wide limit for certain types of leases/tokens. | Compare against server duration configuration. |
| **Auth mount/secret mount TTL** | `default_lease_ttl` and `max_lease_ttl` on the mount can cap the corresponding token/secret. | Read `vault auth tune` or `vault secrets tune` as permitted. |
| **Role or engine** | An AppRole, Database, PKI, or secret engine role can separately cap TTL/renewability. | Read the relevant role/engine directly; do not modify things indiscriminately. |
| **Maximum lifetime from creation** | A lease cannot be extended indefinitely through short renewals alone. | Check creation time/TTL, max TTL, and lookup results. |
| **Token `explicit_max_ttl`** | For tokens bound by an absolute lifetime, renewal must respect the cap. | `vault token lookup`, auth/role configuration. |
| **Periodic token** | Has its own period-based renewal rules, though it can still be bounded by explicit max TTL or revoked. | Identify token type, period, and active limits. |
| **Secret backend disallows renewal** | The lease may be non-renewable or renewal may be rejected by the backend. | `renewable`, engine endpoint, and server audit logs. |
| **Token/lease expired or revoked** | No valid object remains to renew. | Lookup or test operation with appropriate permissions; check revoke/expiry events. |

Some durations may be rounded or adjusted relative to the requested value; therefore, always use the **actually observed result** as the basis for scheduling. Do not automatically increase `increment` until you get 200: this behavior can increase errors, does not change the maximum limit, and may trigger rate limiting.

**Distinguishing limit types:** `default_lease_ttl` is the default value when no other request/setting is provided; `max_lease_ttl` or the role/engine's max TTL is the higher ceiling. However, not every mechanism uses these parameters identically, so verify against the actual engine.

## 5. Renewing a **Dynamic Secret Lease** via Vault CLI and HTTP API

To verify behavior, use an **isolated test Vault** with the Database secrets engine enabled and a role `orders-read` authorized to issue dynamic credentials. This scenario requires a real database backend or a full test environment; do not assume a default Vault dev server already has a Database role configured.

### 5.1. Observing the Lease When Issuing a Secret

~~~bash
# VAULT_ADDR, CA, and auth credentials are provided securely from the environment.
# Do not hardcode Vault tokens or DB passwords in source code.
vault read -format=json database/creds/orders-read |
  jq '{
    lease_id: .lease_id,
    lease_duration: .lease_duration,
    renewable: .renewable
  }'
~~~

The command intentionally displays metadata only. If logs/monitoring systems are broadly shared, you should also **mask or hash the lease ID**, as it is an operational identifier that may relate to revoke/lookup permissions. The raw response may contain a username/password and should not be saved to files or logs.

If there is no `lease_id` or `renewable=false`, do not register renewals by guessing an ID from a KV path. Standard static KV secrets do not have a dynamic lease to renew.

### 5.2. Renewing with the CLI

~~~bash
# Only use a lease ID for a test credential that you own.
# Example intentionally uses a placeholder and contains no real secret.
vault lease renew -format=json -increment=30m \
  "database/creds/orders-read/<lease-id-test>" |
  jq '{
    lease_id: .lease_id,
    granted_seconds: .lease_duration,
    renewable: .renewable
  }'
~~~

`-increment=30m` is the **requested duration**. The `granted_seconds` field in the filtered JSON is the `lease_duration` returned by Vault after processing. If the command fails, read the error code and classify it: unauthorized token, expired lease, non-renewable lease, invalid ID, or backend rejection.

Read the status after renewal:

~~~bash
vault lease lookup -format=json \
  "database/creds/orders-read/<lease-id-test>" |
  jq '.data | {
    ttl: .ttl,
    renewable: .renewable,
    expire_time: .expire_time
  }'
~~~

`ttl` from lookup is the **remaining TTL at the moment of lookup**, because time continued to elapse after the renewal. Therefore, do not expect `ttl` to equal `lease_duration` from the previous response exactly; it may be smaller due to latency. Some metadata fields depend on the Vault version, policy, and lease type.

### 5.3. Renewing via the API

Common endpoint for dynamic leases:

~~~http
PUT /v1/sys/leases/renew
X-Vault-Token: <Vault client token>
Content-Type: application/json

{
  "lease_id": "database/creds/orders-read/<lease-id-test>",
  "increment": 1800
}
~~~

Vault only accepts the request when the token/permissions qualify and the lease is valid. A renew response typically contains `lease_id`, `lease_duration`, and `renewable`. Depending on the API/engine, `data` may also be present; never log the entire response just to find the TTL.

Example checking expected results in a test environment:

~~~text
Request increment:     1800 s
Server lease_duration: 900 s
Client next schedule:  based on 900 s and the response receipt timestamp
~~~

Do not treat `increment` as the lease's new TTL value.

## 6. Renewing a **Vault Client Token** Is a Separate Flow

The Vault client token is the credential Spring Vault uses to call the API. It has its own `ttl`, `renewable`, and limits. It **does not mean the same thing** as a database dynamic secret's `lease_id`.

Token self-renewal API:

~~~http
POST /v1/auth/token/renew-self
X-Vault-Token: <Vault token being renewed>
Content-Type: application/json

{
  "increment": 1800
}
~~~

A token renewal response usually places the token duration in `auth.lease_duration`, not always at the root `lease_duration` like a secret engine lease response. Other fields such as `auth.renewable` and token metadata also reside in the `auth` object.

For a test token attached to the CLI environment:

~~~bash
# CONFIRM you are using a revocable test token, not a root/shared token.
vault token lookup -format=json |
  jq '.data | {
    ttl: .ttl,
    renewable: .renewable,
    explicit_max_ttl: .explicit_max_ttl
  }'

# Renew the current CLI token itself, displaying metadata only.
vault token renew -format=json -increment=30m |
  jq '.auth | {
    granted_seconds: .lease_duration,
    renewable: .renewable
  }'
~~~

**Important note:** `vault token renew` without a token ID usually operates on the **CLI's current token**. If `VAULT_TOKEN` or a credential helper points to an admin/root token, you will modify that token by mistake. Do not use production tokens or shared tokens for practice.

When a token expires or cannot be renewed, `SessionManager` may need to **re-authenticate** via `ClientAuthentication` (Kubernetes JWT, AppRole, GCP workload identity, etc.) if the mechanism in use supports it. `TokenAuthentication` takes a static token and has no built-in way to replace the credential. Re-authentication can create a **new token** rather than renewing the old one; monitoring and tests must distinguish between these two events.

## 7. Computing the Renewal Schedule from the *Granted* TTL

A conservative rule is to schedule renewal **before** expiration, using the latest duration returned by the server plus a buffer for network/scheduler latency. Not every renewal request is guaranteed to be accepted, so there must be an error-handling path when rejected.

Suppose a renewal response arrives at 13:00:00 with `lease_duration=600` seconds. A simple policy sets a safety window of 20% of TTL or at least 10 seconds (for sufficiently long TTLs). Then it attempts renewal around 13:08:00, leaving about 120 seconds to handle failures. This is only an *example policy*; Spring Vault may use a different schedule and buffer depending on version/configuration—do not treat this formula as the framework's default schedule.

### Reference Formula

Let:

- \(t_r\): timestamp when the response is received, measured with a monotonic clock when possible.
- \(T_{\mathrm{granted}}\): number of seconds returned by Vault.
- \(M\): minimum safety margin suited to SLA/network.

We can set:

\[
t_{\mathrm{estimated\ expiry}} \approx t_r + T_{\mathrm{granted}}
\]

and:

\[
t_{\mathrm{next\ renew}} = t_r + \max(0, T_{\mathrm{granted}} - M)
\]

This is a **conservative client-side estimate**. The server determines actual expiration; due to transmission latency and when the server calculates TTL, a safety margin is required. With very short TTLs, do not wait near expiration; instead inspect role/mount configuration, timeouts, and system load.

### Java: Representing Custom Scheduling Logic That Can Be Unit Tested

The snippet below **does not call Vault itself** and **does not replace `SecretLeaseContainer`**. It illustrates how a custom adapter computes wait delay based on the *granted* TTL.

~~~java
import java.time.Duration;

public final class LeaseRenewalSchedule {

    private LeaseRenewalSchedule() {}

    /**
     * grantedTtl comes from the Vault response; call only for renewable leases.
     * Returns the delay from response receipt until the next renewal attempt.
     */
    public static Duration nextAttemptAfter(Duration grantedTtl) {
        if (grantedTtl == null || grantedTtl.isZero() || grantedTtl.isNegative()) {
            throw new IllegalArgumentException("Granted TTL must be positive");
        }

        long seconds = grantedTtl.getSeconds();
        if (seconds < 3) {
            return Duration.ZERO; // Insufficient safety margin for scheduler.
        }

        long safetySeconds = Math.max(2, Math.min(60, seconds / 5));
        long delaySeconds = Math.max(0, seconds - safetySeconds);
        return Duration.ofSeconds(delaySeconds);
    }
}
~~~

With a granted TTL of 600 seconds, the code takes a safety margin of 60 seconds (`min(60, 600/5)`), returning 540 seconds. With a 120-second TTL, the safety margin is 24 seconds, returning 96 seconds. In a real application, add jitter to prevent multiple instances from renewing simultaneously, limit concurrency, enforce finite timeouts, and handle `renewable=false` or an unreachable Vault.

**Do not confuse a delay duration with an absolute timestamp:** after receiving a new renewal response, you must update the TTL and schedule. Do not continue using the deadline from the old response.

## 8. Integrating with Spring Vault: Self-Managed or `SecretLeaseContainer`?

### Case A: `VaultTemplate` One-Time Secret Read

~~~java
VaultResponse response =
        vaultTemplate.read("database/creds/orders-read");
~~~

This call retrieves a dynamic credential if the engine is configured. However, **simply reading `VaultResponse` does not mean the client is managing lease renewal**. The application must decide who tracks `lease_id`, updates credentials, renews/revokes, and refreshes database connections. Never let a background task generate new credentials every few seconds without cleaning up old accounts.

### Case B: Using `SecretLeaseContainer`

Spring Vault provides `SecretLeaseContainer` to manage requested secrets, emit lease events, and perform renewal/rotation according to secret characteristics and configuration. Illustrative bean registration pattern:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.core.lease.SecretLeaseContainer;
import org.springframework.vault.core.lease.domain.RequestedSecret;

@Configuration
class VaultLeaseConfig {

    @Bean
    SecretLeaseContainer secretLeaseContainer(VaultTemplate vaultTemplate) {
        SecretLeaseContainer container = new SecretLeaseContainer(vaultTemplate);
        container.addRequestedSecret(
                RequestedSecret.renewable("database/creds/orders-read"));
        return container;
    }
}
~~~

This pattern illustrates the concept for Spring Vault versions that expose these APIs. In a project, check how the `SecretLeaseContainer` bean starts/stops in the Spring context, listeners, minimum renewal interval, and how consumers receive new credentials in your specific version. If Spring Cloud Vault already auto-configures secret lease management, avoid registering a second container managing the same secret unintentionally.

A consumer such as a JDBC pool must have a mechanism to **switch to the rotated credential**; `SecretLeaseContainer` receiving events does not automatically replace all existing DB connections. For non-renewable secrets, the mechanism may need to request re-issuance instead of renewing the old lease.

### Case C: Token Lifecycle via `SessionManager`

A `SessionManager` such as `LifecycleAwareSessionManager` manages the **Vault token** according to the authentication configuration. `SecretLeaseContainer` manages **secret leases**; the two interact, but neither can directly replace the other. When a parent/session token is revoked, the survival of associated secret leases can be affected by Vault's lease/token hierarchy and revocation rules.

~~~mermaid
flowchart TD
    A["ClientAuthentication"] --> B["SessionManager: Vault client token"]
    B --> C["VaultTemplate"]
    C --> D["Database secrets engine"]
    D --> E["Dynamic secret + lease_id + lease_duration"]
    E --> F["SecretLeaseContainer or custom lease manager"]
    F --> G["Renew request: increment"]
    G --> H["Vault renew response: actual lease_duration"]
    H --> I["Update deadline + credential consumer"]
    B --> J["Independent token renew/reauth"]
~~~

## 9. Error Handling: Server Grants Less, Rejects, or Loses Connectivity

| Scenario | What Is Observed | Appropriate Handling |
| --- | --- | --- |
| Renew 2h, Vault grants 15m | HTTP succeeds; `lease_duration=900`. | Update TTL/deadline to 900 seconds; investigate limits if this fails SLA. |
| Renew returns `renewable=false` | Cannot assume another renewal will succeed. | Plan to issue a new credential or degrade service if replacement is impossible. |
| Renew returns `403 permission denied` | Token lacks permissions, is invalid, or lease is rejected depending on endpoint. | Separate `sys/leases/renew` permissions from auth/policy and lease state; do not use a high-privilege token to mask errors. |
| Renew `404`/invalid lease | Lease ID does not exist, expired/revoked, or wrong mount/path. | Verify issuance source and lookup (if permitted); request a new credential when appropriate. |
| Renew HTTP `5xx` | Temporary server/backend error. | Bounded retry with backoff/jitter, track remaining TTL; do not report false success. |
| Timeout or connection refused | Unclear whether server received/applied renewal. | Check connectivity, perform controlled lookup upon recovery, avoid unbounded duplicate credential issuance. |
| TTL expires during Vault outage | Credential may become invalid even though the app still holds the password in memory. | Enter degraded state, stop actions requiring lost privileges, attempt recovery/rotation per runbook. |
| Context closes during renew | Scheduler/job and HTTP request may race. | Cleanly stop new tasks, close resources, verify revocation outcome if required. |

**403 errors must be separated by endpoint.** `/v1/auth/token/renew-self` pertains to the token, `/v1/sys/leases/renew` pertains to the lease, and `/v1/secret/data/...` pertains to KV access. A Vault policy error or expired token may yield the same HTTP code, but the remediation differs.

When reacquiring credentials after a failed renewal, avoid tearing down active connections before the new credential is verified to work. For a database pool, a transition phase may be needed to drain old connections and open new ones; for TLS client certificates, reload `SSLContext`/keystore or perform a rolling restart while independently checking certificate expiration.

## 10. Practice: Analyzing TTL Along a Timeline

Consider a lease issued at 09:00 with an initial TTL of 1,200 seconds. The application starts using the credential, then performs two renewals:

| Timestamp | Operation | Desired | Vault Returns | Expected Expiry from New Result |
| --- | --- | --- | --- | --- |
| 09:00 | Issue lease | Request DB credential | `lease_duration=1200` (20m) | 09:20 |
| 09:12 | Renew A | `increment=3600` (60m) | `lease_duration=900` (15m) | Around 09:27 |
| 09:23 | Renew B | `increment=3600` (60m) | `lease_duration=240` (4m) | Around 09:27 |
| 09:25 | Lookup | Measure remaining TTL | `ttl≈120` | Around 09:27 |
| 09:27 | Expiry | Cannot renew further | Lease expired | Must request new issuance from engine |

The table is a **hypothetical scenario** with rounded timestamps. Server-returned TTL is a relative number of seconds from processing/response time; actual expiration may shift due to latency, scheduling, or backend mechanics. Note carefully: **Renew B succeeded but did not push expiry past 09:27**. This signals that an overall lifetime cap may have been reached; real system data must be checked to confirm the cause.

### Three Diagnostic Questions

1. Is the client calculating deadlines using `requested increment` instead of `granted lease_duration`?
2. Is the token used for renewal still valid, authorized, and unaffected by max TTL/role limits?
3. Is this lease actually renewable in the engine and still accepted by the backend, or must a new credential be issued?

If you only look at HTTP 200 and assume every renewal extends life by 60 minutes, the system may keep using a DB password after the backend revokes it, causing sudden authentication failures.

## 11. Integration Testing: Must Verify the Granted TTL

### Unit Test Layer: Mocked Responses

Use a mock for the renew API returning:

~~~json
{
  "lease_id": "database/creds/orders-read/<lease-id-test>",
  "renewable": true,
  "lease_duration": 240
}
~~~

Assume the client requested `increment=3600`. The right assertion is that the **new schedule is based on 240 seconds** (with a safety margin), not 3,600 seconds.

Java test example for the scheduling helper in Section 7:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.time.Duration;
import org.junit.jupiter.api.Test;

class LeaseRenewalScheduleTest {

    @Test
    void usesGrantedTtlRatherThanRequestedIncrement() {
        // Hypothetical request: increment=3600; server only grants 600 seconds.
        Duration grantedByServer = Duration.ofSeconds(600);

        assertEquals(
                Duration.ofSeconds(540),
                LeaseRenewalSchedule.nextAttemptAfter(grantedByServer));
    }

    @Test
    void rejectsAbsentOrInvalidTtl() {
        assertThrows(IllegalArgumentException.class,
                () -> LeaseRenewalSchedule.nextAttemptAfter(Duration.ZERO));
    }
}
~~~

This only tests the scheduling helper; a complete client test must verify response parsing, deadline updates, `renewable` flag changes, and timeout errors. Do not mistake `LeaseRenewalSchedule` for a built-in Spring Vault API; it is a custom illustrative class in this lesson.

### Integration Layer: Real Vault + Engine

Set up a staging/test environment with the Database secrets engine connected to a test DB, using a role issuing credentials with a low TTL and clear renewal policy. Steps:

1. Use a **test-only** workload/token to read `database/creds/orders-read`, store lease metadata in memory, and verify the DB account works.
2. Call renew with an `increment` larger than the backend's configured limit; read back the granted `lease_duration`.
3. Use lookup and deadline-bounded polling to verify remaining TTL; do not use fixed `Thread.sleep` as a source of truth.
4. Refresh the credential/connection pool before the lease actually expires; when needed, verify the old account is revoked by the backend as designed.
5. Separately test non-renewable leases, expired/revoked tokens, backend unavailability, HTTP `5xx`/timeouts, policy permission errors, and shutdown.
6. Clean up test leases/accounts/roles afterward so test DB resources do not linger unexpectedly.

Never lower TTLs or revoke production tokens for testing. Use non-sensitive data, a separate Vault, and a separate DB. When defining test timing, inspect the actual initial TTL granted; Vault may enforce a limit different from the role's desired value.

### Verification Matrix

| Test | Request | Expected Assertion |
| --- | --- | --- |
| Full requested duration granted | `increment=300s` | Actual returned `lease_duration` and corresponding deadline; need not be exactly 300s if adjusted by server. |
| Renewal capped | `increment=3600s` | Granted TTL smaller than requested; client stores granted TTL. |
| Renew near max TTL | Large request when little time remains | May return short TTL or reject renewal; no infinite loop requesting increases. |
| Lease `renewable=false` | Attempt to renew non-renewable lease | Error reported clearly; app prepares to acquire a new credential. |
| Token used for renew expires | Renew secret lease | Handle token/session first; do not assume the secret expired simultaneously. |
| Network loss after sending renew | Timeout | Handle uncertain state, look up safely when recovered. |
| Dynamic credential revoked | Renew and use DB | Old lease/credential rejected; consumer handles rotation. |
| `ApplicationContext.close()` | Close Spring context while scheduler runs | Stops new tasks; resources closed, no retries continue after shutdown. |

## 12. Operations and Monitoring TTL Discrepancies

Do not log credentials, client tokens, secret payloads, or private keys. Observe only enough metadata to detect incidents:

| Suggested Metric/Event | Meaning | Usage |
| --- | --- | --- |
| `vault_lease_renew_requested_seconds` | Renewal duration requested by client. | Compare against server-granted TTL. |
| `vault_lease_renew_granted_seconds` | TTL from renewal response. | Input for calculating the next schedule. |
| `vault_lease_remaining_seconds` | Remaining TTL at lookup/observation. | Alert when below credential rotation threshold. |
| `vault_lease_renew_failure_total` | Renewal failures by cause/engine. | Detect retry loops, permission errors, outages. |
| `vault_token_renew_failure_total` | Token renewal failures specifically. | Distinguish from secret lease errors. |
| `vault_secret_rotation_success_total` | Consumer adopted new credential. | Avoid "received new secret" while pool has not reloaded. |
| `vault_lease_expired_before_refresh_total` | Credential expired before replacement. | Signal scheduling/rotation bug or outage. |

These are **suggested metric names**, not default metrics guaranteed to be emitted by Spring Vault. Separate labels by service, engine, operation type, and outcome; never use raw `lease_id` or tokens as labels, which risks metadata exposure and high cardinality.

A useful alert rule is a **continuously dropping ratio of granted TTL to requested duration** or repeated successful renewals whose deadline stops advancing. This pattern often warns of an approaching max TTL or backend policy change, signaling time to prepare a new credential.

### Retries and SLA

- Perform bounded retries only for recoverable errors such as network issues or `5xx`; use backoff and jitter.
- For `renewable=false`, invalid lease ID, revoked state, or policy `403`, prioritize fixing the root cause and issuing a new credential within allowed permissions.
- Very short granted TTLs must be compared against the time needed to obtain a new credential, reconnect to the DB, TLS latency, and deployment schedules. If TTL is shorter than required recovery time, even "successful" renewals cannot ensure availability.
- On shutdown, stop the scheduler/`SecretLeaseContainer` cleanly per lifecycle; revoking tokens/leases must respect ownership so shared credentials are not inadvertently revoked.

## 13. Common Mistakes and Fixes

**Mistake 1 – Treating `increment` as the granted TTL.** Client requests 1 hour and caches for 1 hour even though Vault only grants 10 minutes. Fix: parse `lease_duration` from the renew response and reschedule from the new TTL.

**Mistake 2 – Reading only the `renewable` flag.** A `true` flag does not guarantee permission remains or max TTL hasn't been reached. Fix: check the renew API result, actual returned TTL, and token/backend state.

**Mistake 3 – Confusing token renewal with secret lease renewal.** Client renews the Vault token via `auth/token/renew-self` and keeps using a revoked DB password. Fix: manage token lifecycle and each dynamic secret lease independently, and verify credentials in consumers.

**Mistake 4 – Treating static KV reads as dynamic leases.** A `VaultTemplate.read("secret/data/...")` call does not imply a renewable lease. Fix: check `lease_id`/`renewable` on the actual engine, and use rotation/versioning for static secrets.

**Mistake 5 – Assuming an HTTP timeout means renewal was rejected.** Vault may have processed the request before the client lost connectivity. Fix: handle uncertain state, perform lookup when authorized/connected, and limit retries.

**Mistake 6 – Measuring renewal success without measuring the deadline.** The server may return 200 while granted TTL shrinks toward max TTL. Fix: track granted TTL and projected expiration after every renewal.

**Mistake 7 – Failing to update consumers when a new secret arrives.** The agent/`SecretLeaseContainer` obtained another credential, but the JDBC pool or TLS runtime still uses the old one. Fix: register appropriate event/refresh handlers and verify new connections actually use the new credential.

## 14. Project Adoption Checklist

Before operating in production, the development team should confirm:

1. **Right target:** are you renewing a Vault token or a dynamic secret lease? Does the static secret actually have a lease?
2. **Right identifier:** is there a real `lease_id` from the engine and appropriate renew permissions?
3. **Right response field:** read `auth.lease_duration` for token responses and `lease_duration` for secret lease responses per actual API.
4. **Right deadline:** schedules are computed from granted TTL and response receipt time, with buffer/timeout/jitter.
5. **Right limits:** system/mount/role/backend TTLs have been checked, and renewability, max TTL, and expiration conditions are understood.
6. **Right consumer:** DB passwords, connection pools, or certs/keys are rotated/reloaded when needed.
7. **Right error reaction:** classify network errors, HTTP 403, non-renewable leases, revocations, and max TTL; no blind retries.
8. **Right permissions:** token/session uses least-privilege policies, without granting root/wildcard just to renew.
9. **Right observability:** filtered logs/metrics provide evidence of server-granted TTLs without leaking secrets/tokens.
10. **Right testing:** covers server granting full duration, shorter duration, rejections, and disconnects; verifies `ApplicationContext` stops background tasks.

**Conclusion:** in Spring Vault, `increment` is the client's renewal **request**; `lease_duration`/`ttl` returned by the server is the **actual outcome** you must act upon. By clearly separating tokens from secret leases, re-reading every renewal response, respecting TTL caps, and ensuring consumers swap credentials before expiration, a Java application can use KV, Database, Transit, and PKI more reliably while honoring Vault policies and credential lifecycles.
