# Handling Invalid, Expired, or Exhausted SecretIds

## 1. Context: Why Can AppRole Login Fail?

In **Spring Vault**, a Java application can use **AppRole authentication** to obtain a Vault token before calling `VaultTemplate` to read KV secrets, request Transit encryption, issue PKI certificates, or access dynamic secrets. AppRole is especially useful for workloads lacking a built-in authentication method tied to the deployment platform. An AppRole uses a **RoleID** to identify the role; when the AppRole requires a **SecretID**, the workload must also supply a valid SecretID.

A common issue is an application starting up normally yet failing to obtain a Vault token, or only some instances in the same deployment succeeding at login. Causes can include an **invalid SecretID**, **an expired TTL**, **exhausted usage count**, or CIDR policy restrictions. These cases sometimes return similar-looking error responses, so you must inspect the SecretID provisioning source and Vault configuration rather than guessing from a single error line.

After this lesson, you will be able to:

- Distinguish the lifecycles of **SecretID**, **Vault client token**, and **secret lease**.
- Isolate RoleID/SecretID mismatches, TTL expiration, exhausted usage counts, revoked SecretIDs, and IP constraints.
- Inspect AppRole via HTTP API / Vault CLI with appropriate administrative privileges while minimizing secret exposure.
- Configure, handle errors, and plan SecretID re-issuance for Spring Vault / Spring Cloud Vault.
- Design integration tests and monitoring to catch AppRole issues before they impact the application.

> In this lesson, the AppRole mount is assumed to be `auth/approle/` and the role name is `payments-service`. These are example values; real environments may use a different authentication mount or a different Vault Enterprise namespace.

## 2. Understanding RoleID, SecretID, and Tokens Accurately

```mermaid
sequenceDiagram
    participant Deployment as Credential provisioning system
    participant App as Java workload
    participant Spring as Spring Vault authentication
    participant Vault as Vault auth/approle
    participant API as Vault secrets engines

    Deployment->>App: Deliver RoleID + SecretID over secure channel
    App->>Spring: Initialize ClientAuthentication
    Spring->>Vault: POST /v1/auth/approle/login
    Note over Spring,Vault: {role_id, secret_id}
    Vault->>Vault: Validate role, SecretID, TTL, uses, CIDR
    alt Credentials valid
        Vault-->>Spring: auth.client_token + token TTL
        Spring->>API: Call KV / Transit / PKI with X-Vault-Token
        API-->>App: Data or operation result
    else SecretID rejected
        Vault-->>Spring: HTTP 4xx + errors
        Spring-->>App: Authentication failure; no new token
    end
```

| Component | Who Creates It and What Is It For? | What Does Expiration or Exhaustion Mean? |
| --- | --- | --- |
| **RoleID** | Identifies an AppRole; obtained from role config or admin API. | Not a token for calling secrets engines; a mismatched RoleID cannot log in with a SecretID belonging to another role. |
| **SecretID** | Credential bound to an AppRole, usually issued per workload/deployment. | Has `secret_id_ttl`, `secret_id_num_uses`, and optional CIDR limits; can expire, run out of uses, be revoked, or mismatch the role. |
| **Vault client token** | Returned after a successful AppRole login. | Has a TTL, renewability, policies, and optional `token_num_uses`; lifetime is independent of the SecretID used at login. |
| **Secret lease** | Some secrets engines such as database issue dynamic secrets with a `lease_id`/TTL. | An expired lease needs renewal or a new secret; this is not a SecretID error. |

For example, a SecretID with `secret_id_num_uses = 1` permits only **one successful login** using that SecretID. The token returned from that login can continue operating within its own TTL and permissions. If the application restarts or needs to log in again, the old SecretID is no longer eligible. Renewing an active token, when renewable, does not require reusing the SecretID.

**Note:** `secret_id_num_uses = 0` means unlimited SecretID uses. Do not infer from this setting that the SecretID never expires: TTL, CIDRs, and revocation still apply. Likewise, `token_num_uses` on the Vault token is a separate counter.

## 3. Distinguishing Root-Cause Categories

| Situation | Common Symptom | How to Confirm | Resolution |
| --- | --- | --- | --- |
| Wrong SecretID or wrong RoleID | Login fails on the very first attempt; may report `invalid secret id`. | Cross-check RoleID, role name, mount, and credential source; if authorized, look up SecretID/accessor. | Issue the right SecretID for the target role and fix config mapping. |
| SecretID TTL expired | Logged in previously; new logins fail after some time or upon restart. | Compare `creation_time`, `expiration_time`, and `secret_id_ttl` against login time. | Issue new SecretIDs on an appropriate schedule; shorten time from issuance to login. |
| SecretID uses exhausted | One instance succeeds while other instances or subsequent restarts fail. | Check `secret_id_num_uses`, total logins, and whether SecretID is shared across replicas. | Issue per-instance SecretIDs or choose an intentional use-count policy. |
| SecretID revoked | Previously valid credential suddenly fails on new logins. | Check issuance/revocation history, audit logs, and accessor if authorized. | Investigate cause and issue a replacement SecretID; revoked SecretIDs cannot be restored. |
| CIDR mismatch | Fails only on certain nodes, subnets, or NAT environments. | Check `secret_id_bound_cidrs`, role bindings, and the source IP Vault actually sees. | Adjust connection origin or CIDRs per policy. |
| Wrong auth mount / namespace | Login fails in one environment despite valid credentials. | Match `/v1/auth/<mount>/login` and the role's namespace. | Fix mount path/namespace; avoid testing credentials against the wrong environment. |
| Response wrapping expired or already unwrapped | Fails to retrieve SecretID before AppRole login. | Check TTL/uses of the **wrapping token**, unwrap events, and delivery timing. | Issue a fresh wrapping token; never confuse a wrapping token with a SecretID. |

There is no **fixed HTTP status** that reliably distinguishes "wrong", "expired", and "exhausted". AppRole login may return HTTP `4xx` with a generic error message; exact details depend on the endpoint, configuration, and Vault version. Never log full responses or requests carrying credentials just to diagnose a failure.

## 4. Ordered Diagnostic Procedure

### Step 1 — Verify Path, Vault Namespace, and Role

Standard AppRole login uses:

```http
POST /v1/auth/approle/login HTTP/1.1
Host: vault.example.internal:8200
Content-Type: application/json

{"role_id":"<role-id>","secret_id":"<secret-id>"}
```

`approle` is the **auth mount**, not the role name. If AppRole is mounted under `auth/apps/`, the endpoint must be `/v1/auth/apps/login`. On Vault Enterprise, the namespace must match where the credential was issued. Verify this before inspecting the SecretID value, especially when multiple Vault clusters share similar role names.

An admin role can inspect the RoleID by role name (requires appropriate capability):

```bash
vault read auth/approle/role/payments-service/role-id
```

The retrieved RoleID must match what was supplied to the application. A SecretID issued for role A is never valid with role B's RoleID.

### Step 2 — Verify SecretID Source and Format

On the workload, verify the **data source**: secret store/orchestrator, deployment config, refresh timing, and environment variable names. Common mistakes include passing a **SecretID accessor** (for administration) instead of the **actual SecretID** (for login), pulling credentials from the wrong environment, or copying unintended newlines or whitespace.

To test connectivity and HTTP status cleanly in a **test environment**, you can send a request without printing the token or JSON response to the terminal:

```bash
jq -n \
  --arg role_id "$VAULT_ROLE_ID" \
  --arg secret_id "$VAULT_SECRET_ID" \
  '{role_id: $role_id, secret_id: $secret_id}' |
curl --silent --show-error \
  --output /dev/null --write-out 'AppRole login HTTP %{http_code}\n' \
  --request POST --header 'Content-Type: application/json' \
  --data-binary @- "${VAULT_ADDR}/v1/auth/approle/login"
```

`VAULT_ROLE_ID` and `VAULT_SECRET_ID` must come from a secure test environment. Only check status here; **a successful login still consumes one SecretID use**, so do not run it repeatedly when `secret_id_num_uses` is limited. Never enable shell tracing (`set -x`) and never save payloads/secrets/tokens into logs or command history.

### Step 3 — Check TTL, Use Count, and IP Limits

An operator authorized to read role configuration can run:

```bash
vault read auth/approle/role/payments-service
```

Fields to inspect:

- `bind_secret_id`: if enabled, AppRole requires a SecretID at login.
- `secret_id_ttl`: how long a SecretID can be used to log in from issuance, per active config.
- `secret_id_num_uses`: number of logins allowed per **each** SecretID (`0` means unlimited uses).
- `secret_id_bound_cidrs`: restricts source addresses accepted when presenting the SecretID.
- `token_bound_cidrs`: restricts IPs using the **post-login token**, distinct from restricting the SecretID at login.
- Token TTL/policy settings: govern the session after a token is issued.

If you hold the issued **SecretID accessor**, you can query Vault for metadata without passing the raw SecretID through admin commands:

```bash
vault write -format=json \
  auth/approle/role/payments-service/secret-id-accessor/lookup \
  secret_id_accessor="$SECRET_ID_ACCESSOR"
```

Where authorized, you can also look up by the SecretID itself via `/v1/auth/approle/role/payments-service/secret-id/lookup`; **never enter a SecretID directly on the command line** if the host retains command history or allows process monitoring. Lookup typically returns metadata such as `creation_time`, `expiration_time`, `secret_id_ttl`, `secret_id_num_uses`, CIDRs, and accessor; it **is not an API guaranteed to expose remaining uses**. Once a SecretID has expired, run out of uses, or been deleted, lookup may return no record. Correlate provisioning logs, protected Vault audit logs, and deployment data to draw conclusions.

An easily missed scenario is **multiple replicas sharing a single-use SecretID**. Replica A logs in, while replicas B and C fail even though all three share valid RoleID and SecretID values. Later, restarting A can also fail when it needs a fresh login. Distribute credentials with use counts sized for your scaling and restart model.

### Step 4 — Inspect Vault Audits and Failure Timing

Record `request_id` (if available), timestamp, auth mount, workload name, HTTP status, and error category. Compare when the SecretID was issued against when the workload **actually logs in**, not merely when the pod/container started. Check node clocks, rollout pipelines, distribution queues, and startup delays.

Vault audit logs help trace request paths and outcomes, provided proper access control and configuration; **never** treat audit logs as a source to extract plaintext SecretIDs. If a password or SecretID is accidentally exposed, handle it as a credential compromise incident: revoke and replace per security policy.

## 5. Safely Issuing and Distributing a New SecretID

An operator authorized to create SecretIDs for the role can call:

```http
POST /v1/auth/approle/role/payments-service/secret-id HTTP/1.1
X-Vault-Token: <authorized-operator-token>
```

Vault returns fields such as `secret_id`, `secret_id_accessor`, TTL, and usage limit. Because this is a **credential issuance** operation, route the response directly into a secret store or secure delivery channel; never send it via tickets, commits, group chats, or CI logs. If your organization uses **response wrapping** (`X-Vault-Wrap-TTL`), deliver the short-lived wrapping token so the workload unwraps once to obtain the SecretID. Wrapping tokens also have their own TTL and single use; a successful unwrap **does not reset the TTL** of a SecretID that was issued earlier.

For applications issuing SecretIDs via CI/CD or a dedicated controller, scope permissions minimally to the exact role and audit issuance actions. Runtime applications only need properly delivered credentials; never grant workloads permission to create and revoke all SecretIDs by default.

Procedure for handling a SecretID that can no longer log in:

1. Identify the immediate cause: wrong mapping, expired TTL, exhausted uses, CIDR mismatch, or revocation; record non-secret evidence.
2. Issue a new SecretID for the **exact role and Vault namespace** with TTL/uses/CIDR suited to the deployment model.
3. Deliver the new credential via secret store or secret injection, avoiding source code, images, artifacts, and logs.
4. Apply the new configuration and ensure instances needing login receive the fresh SecretID **before** old tokens force re-login.
5. Verify login and call a policy-authorized secrets engine endpoint; if policy requires, destroy the old accessor and confirm no workload still depends on it.

**Never use an unbounded retry loop** for invalid SecretID errors. Retrying repeatedly cannot fix wrong credentials and may exhaust any remaining uses if the credential was partially valid. Apply bounded retries with clear backoff only to transient network/Vault errors, and retry real authentication failures only after supplying replacement credentials.

## 6. Spring Vault Integration and Re-Login Behavior

If the application uses **Spring Cloud Vault** to manage connections and authentication for `VaultTemplate`, an illustrative configuration is:

```yaml
spring:
  cloud:
    vault:
      uri: ${VAULT_ADDR}
      authentication: APPROLE
      app-role:
        role-id: ${VAULT_ROLE_ID}
        secret-id: ${VAULT_SECRET_ID}
```

Configuration must be placed in the bootstrap phase matching your Spring Cloud Vault / Spring Boot version (such as `spring.config.import: vault://` where applicable). Environment variables must come from a secret delivery system; never commit real values into YAML. The auth mount path must also be set if not using the `approle` default.

At the **Spring Vault core** level, AppRole is modeled by `AppRoleAuthentication` and `AppRoleAuthenticationOptions`; from these credentials, the session manager obtains tokens for `VaultOperations`/`VaultTemplate`. An options declaration can look like:

```java
import org.springframework.vault.authentication.AppRoleAuthenticationOptions;
import org.springframework.vault.authentication.AppRoleAuthenticationOptions.RoleId;
import org.springframework.vault.authentication.AppRoleAuthenticationOptions.SecretId;

AppRoleAuthenticationOptions options = AppRoleAuthenticationOptions.builder()
        .roleId(RoleId.provided(roleId))
        .secretId(SecretId.provided(secretId))
        .build();
```

`roleId` and `secretId` in this snippet must come from a secure source managed by your deployment system. APIs and auto-configuration mechanisms vary by library version; when using Spring Cloud Vault, prefer your installed version's standard configuration rather than registering an extra custom session manager.

**Critical design point:** a Java session may already hold a valid token, so `VaultTemplate` calls keep succeeding right after the SecretID is exhausted. Failure surfaces only when the session needs a **new login**: restarts, lost tokens, non-renewable tokens, or fresh session creation. Therefore, a test that only reads KV on a running instance does not prove the SecretID is still reusable.

When AppRole login fails, Spring Vault may throw authentication/HTTP-layer exceptions depending on version. Classify errors at configuration/startup and monitoring boundaries—**never** catch all `VaultTemplate` exceptions and silently return blank secrets or bypass security. A `403` when reading KV **after login** is normally an ACL policy issue, not proof of a bad SecretID. Separate the two failure points: **logging in for a token** and **using the token against secrets engines**.

## 7. Multi-Instance Strategies and Credential Rotation

| Design | Benefit | What Must Be Controlled |
| --- | --- | --- |
| Dedicated SecretID per replica/instance | Isolates leaks and usage counts; allows individual revocation. | Issuance, distribution, and revocation tied to instance lifecycle. |
| Single-use SecretID | Minimizes reuse of a previously used credential. | Re-login after restart will fail; must mint a new one per session or startup. |
| Multi-use SecretID, short TTL | Tolerates a few restarts within a time window. | Restrict credential access, track TTL expiration, and cap instance count. |
| Unlimited-use SecretID | Fits some environments with long-lived credential management. | Risk of reuse if leaked; requires strict TTL, rotation, and auditing. |
| Response wrapping | Avoids passing raw SecretIDs across intermediate systems. | Wrapping token unwraps once with its own TTL; lost tokens require re-issuance. |

When rolling out multiple pods, avoid copying one `num_uses=1` SecretID into a shared Kubernetes Secret for the entire deployment and expecting every pod to log in. Instead, issue per-instance SecretIDs or choose `num_uses` based on expected logins including restarts, reschedules, and recoveries. If your platform already supports workload-identity auth such as **Kubernetes auth**, evaluate whether AppRole and SecretID lifecycles are still appropriate.

Decision flow when login failures are detected:

```mermaid
flowchart TD
    A[AppRole login failed] --> B{Correct Vault URI, mount, namespace?}
    B -- No --> C[Fix routing and configuration]
    B -- Yes --> D{RoleID matches role?}
    D -- No --> E[Fix RoleID and mapping]
    D -- Yes --> F[Check SecretID source, lookup, and issuance history]
    F --> G{SecretID has valid TTL, uses, CIDR?}
    G -- No --> H[Issue and distribute fresh SecretID]
    G -- Yes or unclear --> I[Inspect audits, NAT, ACLs, and Vault errors]
    H --> J[Controlled re-login]
    I --> J
    C --> J
    E --> J
    J --> K{Login succeeded?}
    K -- Yes --> L[Verify token and secrets engine permissions]
    K -- No --> I
```

## 8. Monitoring, Error Handling, and Integration Testing

In production systems, emit signals for **failed AppRole logins**, **instances without a Vault token**, **re-authentication failure rate**, **token age**, **renewal failures**, and login latency. Track failure thresholds and rates by workload, auth mount, and environment without attaching SecretIDs, tokens, or passwords as metric labels.

Distinguish three error groups for recovery behavior:

| Error Group | Examples | Recommended Handling |
| --- | --- | --- |
| Credential / configuration | Wrong SecretID, expired TTL, exhausted uses, wrong CIDR/mount. | Flag configuration/credential incident, request re-issuance or fix policy; stop infinite retries. |
| Token / session | Token expired, non-renewable, token revoked. | Attempt re-login **only while a valid SecretID remains**; otherwise trigger SecretID rotation. |
| Infrastructure / Vault | TLS timeout, connection error, Vault sealed/unavailable, `5xx`/rate limiting. | Bounded retries with backoff while monitoring infrastructure health. |

A useful **integration test suite** against an isolated test Vault:

| Scenario | Setup | Verification Outcome |
| --- | --- | --- |
| Valid SecretID | Supply RoleID + SecretID with enough TTL/uses. | Login obtains Vault token; `VaultTemplate` reads KV per policy. |
| Wrong SecretID | Replace SecretID with a value not belonging to the role. | Login is rejected; app does not proceed with an empty token. |
| Wrong RoleID | Pair role A's SecretID with role B's RoleID. | Login is rejected; logs expose no credential values. |
| SecretID TTL expired | Issue short TTL in test env, wait past expiration, then try new login. | New login fails; previously issued tokens are evaluated separately. |
| Single-use SecretID | Set `secret_id_num_uses=1`, log in once, then log in again. | Subsequent login with the old SecretID is rejected. |
| Two replicas sharing single-use SecretID | Let two clients log in concurrently with the same credential. | Successful logins never exceed configured limit; remaining replica handles error properly. |
| Revoked SecretID | Destroy SecretID via accessor with authorized privileges. | SecretID can no longer be used for new logins. |
| Invalid CIDR | Connect from a source IP outside the allowed range. | Login is rejected; verify real NAT/proxy IP. |
| Token expired, SecretID still usable | Issue token with shorter TTL than SecretID. | Session acquires a new token per configuration. |
| Token expired, SecretID exhausted | Log in once with single-use SecretID, then force a new login. | App detects need for fresh SecretID without infinite login loops. |

Use only test data and minimal roles/policies. When testing token/SecretID renewal or revocation, never operate on credentials belonging to applications serving live traffic. Tests should verify **authentication** before testing KV, Transit, or PKI to avoid mistaking secrets-engine policy errors for AppRole errors.

## 9. Scenario Exercise

The `payments-service` deployment runs three replicas, all reading `VAULT_ROLE_ID` and `VAULT_SECRET_ID` from the same configuration. The role configures `secret_id_num_uses=1` and a 15-minute SecretID TTL. During a rollout, the first replica starts cleanly while the other two report AppRole errors; 20 minutes later, the first replica restarts and fails too.

**Analysis:**

1. The first successful login consumed the single allowed use. Subsequent replicas cannot reuse that SecretID, even within its TTL.
2. After 20 minutes, the SecretID's TTL has also elapsed, though that does not automatically mean the token issued to the first replica in minute one was revoked when the SecretID expired.
3. Editing the `secret/data/...` policy will not fix `/auth/approle/login` errors; those are two separate stages.
4. Issue fresh credentials per replica/login or align use counts, TTLs, issuance strategy, and distribution with the rollout lifecycle. Perform controlled login tests and verify the token has permissions for the required engine.

**Self-check question:** If Vault returns a login error while SecretID lookup finds no record, can you conclude with certainty that the TTL expired? **No.** That outcome can also result from a wrong SecretID, exhausted uses, revocation, or querying the wrong role/mount/namespace. Correlate issuance records, use limits, timestamps, audits, and deployment logs.

## 10. Key Principles to Remember

- **Pinpoint the failing stage:** AppRole login (`auth/approle/login`) is separate from reading KV/Transit/PKI with a token.
- **Check all three SecretID conditions:** matching role, remaining TTL, and remaining uses; then inspect CIDRs, revocation, and deployment environment.
- **Design for workload lifecycle:** scaling, restarts, and token re-authentication can all trigger new logins.
- **Replace credentials safely:** expired/exhausted SecretIDs cannot be "renewed" like Vault tokens; issue new SecretIDs over secure channels.
- **Protect both credentials and diagnostics:** log minimal metadata, never expose RoleID/SecretID/tokens, and never retry logins infinitely.

In Java systems using **Spring Vault**, handling SecretIDs properly lets `VaultTemplate` maintain secure access to HashiCorp Vault aligned with workload identity and ACL policies, while keeping token lifecycles, secret leases, KV secrets, Transit encryption, and PKI independently operable, observable, and testable.
