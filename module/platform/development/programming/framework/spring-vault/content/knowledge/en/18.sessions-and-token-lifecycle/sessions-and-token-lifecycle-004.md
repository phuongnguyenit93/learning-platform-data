# Token Lookup to Determine Remaining TTL and Renewability

## 1. Why look up a token before deciding to renew?

A Java application using **Spring Vault** typically needs a Vault token for `VaultTemplate` or `ReactiveVaultTemplate` to access HashiCorp Vault: reading KV secrets, calling Transit encryption, requesting PKI certificates, or retrieving dynamic secrets. A token has its own **validity period** and **permissions**. If the application assumes the token always works, Vault calls can fail abruptly when the token expires or is revoked. If the application blindly renews every token, it can also fail on tokens that are not permitted to renew.

**Token lookup** is the operation of querying Vault for the status of the current token, specifically the remaining TTL in seconds (`ttl`) and the `renewable` flag. From there, the application or operations system gains data to decide whether to **keep using the token**, **renew the token**, or **re-authenticate using the workload identity**. The decision also depends on TTL limits, token type, policies, and the actual outcome of a renewal attempt.

After this lesson, you will be able to:

- Call `auth/token/lookup-self` using the Vault HTTP API, Vault CLI, and `VaultTemplate`.
- Correctly interpret `ttl`, `renewable`, `expire_time`, `period`, `creation_ttl`, and `explicit_max_ttl` in the lookup response.
- Distinguish **eligible for renewal** from **guaranteed renewal success**.
- Choose among `auth/token/renew-self`, re-login, and expiration alerts in a Spring Vault application.
- Design monitoring and integration tests for token lifecycle without exposing credentials.

> In the examples, Vault has TLS enabled, a workload authentication method configured (such as Kubernetes, AppRole, or cloud IAM), and the application has already received a token. TTLs and roles are illustrative only; real values depend on the Vault server, auth method, and policies.

## 2. Where does token lookup fit in the session lifecycle?

Spring Vault separates **authentication** from **token usage**. `ClientAuthentication` is responsible for obtaining a token via the configured authentication method; `SessionManager` provides the token to `VaultOperations` requests. A lifecycle-aware session manager, such as `LifecycleAwareSessionManager`, can handle renewal and re-login according to configuration. In reactive applications, the corresponding components are `ReactiveSessionManager` and the reactive lifecycle-aware implementation.

```mermaid
sequenceDiagram
    participant App as Java application
    participant Session as Spring Vault SessionManager
    participant Auth as Workload authentication
    participant Vault as Vault Token API
    participant Engine as KV / Transit / PKI

    App->>Session: Request a valid token
    opt No token yet or re-login needed
        Session->>Auth: Workload login
        Auth-->>Session: Vault token and metadata
    end
    Session->>Vault: GET /v1/auth/token/lookup-self
    Vault-->>Session: ttl, renewable, period, expire_time...
    alt Still valid
        Session-->>App: Token for Vault calls
        App->>Engine: Request with X-Vault-Token
    else Near expiration and renewable
        Session->>Vault: POST /v1/auth/token/renew-self
        Vault-->>Session: New TTL or error
    else Non-renewable or renew failed
        Session->>Auth: Re-login if credentials remain valid
    end
```

The diagram illustrates **decision logic** and does not imply `SessionManager` automatically calls `lookup-self` before every request. Spring Vault can track TTL from login/renew responses and schedule actions itself. Manual lookups should only serve diagnostics or controlled health checks; calling lookup on every request creates unnecessary HTTP overhead and can hit race conditions during token transitions.

### Distinguishing three different lifetimes

| Object | Example | What happens when it expires? |
| --- | --- | --- |
| **Vault client token** | Token created via `auth/kubernetes/login` or `auth/approle/login` | Requests to Vault are rejected; must renew or re-login to obtain a new token. |
| **Login credential** | Kubernetes service-account JWT, AppRole SecretID, cloud identity assertion | May no longer be eligible to **obtain a new token**; does not automatically revoke an already issued Vault token. |
| **Dynamic secret lease** | Database credentials issued by `database/creds/...` | The leased secret has its own TTL/`lease_id`; renew the lease or fetch a new secret independently of token lookup. |

For KV v2, `metadata.version` is only the secret version, not a Vault token or lease lifetime.

## 3. Standard API to look up the application's own token

To inspect the token currently in use, call:

```http
GET /v1/auth/token/lookup-self HTTP/1.1
Host: vault.example.internal:8200
X-Vault-Token: <current-vault-token>
Accept: application/json
```

Vault inspects the token sent in `X-Vault-Token` and returns metadata for **that token itself**. There is no need to put the token in the URL or a JSON payload. Endpoint permission can depend on policies; normally the `default` policy grants self-lookup permission, whereas a token stripped of the `default` policy must be checked for explicit permission.

Abbreviated response (mock figures):

```json
{
  "request_id": "example-request-id",
  "data": {
    "accessor": "example-accessor",
    "creation_time": 1795612020,
    "creation_ttl": 3600,
    "ttl": 420,
    "expire_time": "2026-11-25T14:07:00Z",
    "renewable": true,
    "explicit_max_ttl": 7200,
    "period": 0,
    "num_uses": 0,
    "type": "service",
    "path": "auth/approle/login",
    "policies": ["default", "payments-readonly"]
  }
}
```

Typical values to understand:

| Field in `data` | Meaning | Proper usage |
| --- | --- | --- |
| `ttl` | Remaining TTL **at the moment Vault processes the lookup**, usually in seconds. | Use to gauge urgency; this value counts down over time, not the initial TTL config. |
| `renewable` | Vault marks the token as currently having renewable capability. | Necessary condition for normal renewal, **not a guarantee that renewal will succeed**. |
| `expire_time` | Expiration timestamp when supplied by Vault. | Compare against server/UTC time; use alongside `ttl` to detect clock skew or stale data. |
| `creation_ttl` | TTL assigned when the token was created. | Useful to understand initial configuration; never treat it as remaining TTL. |
| `explicit_max_ttl` | Hard absolute TTL cap assigned specifically to the token (if any). | Can block renewal once reached, even if `renewable=true`. A value of `0` does not mean infinite renewal. |
| `period` | Period of a periodic token; typically `0` for normal tokens. | Eligible periodic tokens can reset their TTL to the period upon renewal; still subject to applicable limits. |
| `type` | Token type, such as `service` or `batch`. | Batch tokens have lifecycle restrictions and do not use standard service token renewal. |
| `num_uses` | Remaining uses applicable to the token or usage limit per response. | Do not confuse with AppRole `secret_id_num_uses`; `0` typically means unlimited uses. |
| `path`, `policies` | Token issuance path and attached policies. | Helps trace permissions without exposing credentials in logs. |
| `accessor` | Administrative token identifier; **not** used in place of the token for HTTP authentication. | Use only in authorized lookup/revocation tasks; protect appropriately. |

Do not assume `ttl = 0` means the token has just expired in **every** case: some tokens without a standard TTL, such as a non-expiring root token, can be represented differently from periodic tokens. Combine `type`, issuance path, `expire_time`, policies, and request status. A truly expired or revoked token may no longer succeed in calling `lookup-self`.

### Looking up via CLI or curl

The Vault CLI provides the quickest way in an admin environment that already holds a token:

```bash
vault token lookup
```

To print only diagnostic metadata and avoid displaying full JSON that might include the token ID:

```bash
vault token lookup -format=json |
  jq '.data | {ttl, renewable, expire_time, creation_ttl, explicit_max_ttl, period, type}'
```

Or use HTTP directly with a token injected via the test environment's secret store:

```bash
curl --fail --silent --show-error \
  --header "X-Vault-Token: ${VAULT_TOKEN}" \
  "${VAULT_ADDR}/v1/auth/token/lookup-self" |
  jq '.data | {ttl, renewable, expire_time, period, explicit_max_ttl, type}'
```

Never place real tokens directly in command lines, documentation, Git, issue trackers, or CI logs. Full lookup output may include `id`/`accessor` and sensitive metadata; select only the fields needed for observation. `lookup-self` is the self-inspection endpoint, whereas looking up arbitrary tokens (such as `auth/token/lookup`) requires different permissions and is rarely needed for standard workloads.

## 4. How to decide whether a token needs and can be renewed

A safe decision requires more conditions than `renewable == true`:

1. **Lookup request succeeds:** the token is still accepted by Vault at lookup time and has `lookup-self` permission.
2. **TTL is low enough to require action:** evaluate `ttl` against an operational threshold accounting for latency, retry time, and re-login capability.
3. **`renewable` is true:** Vault indicates the token has renewable capability; batch tokens or non-renewable tokens should not blindly call `renew-self`.
4. **Still within validity bounds:** max TTL of the auth mount, token role, `explicit_max_ttl`, parent token TTL, and related limits can cause renewal to be denied or shortened.
5. **Renewal result is verified:** after calling renew, read the returned TTL/`renewable` and handle cases where the TTL is shorter than requested or renewal fails.

`ttl` is the remaining seconds calculated on the Vault server. If lookup returns `ttl = 420`, a few seconds later it is already lower than 420. Do not rely on a stale cached lookup snapshot to assume a token is still valid; at the same time, do not issue lookups continuously across concurrent business requests.

```mermaid
flowchart TD
    A[Need to know token state] --> B[GET auth/token/lookup-self]
    B --> C{Lookup succeeded?}
    C -- No --> D[Classify auth, policy, or network]
    D --> E[Re-login if valid credentials exist]
    C -- Yes --> F{Does token need renewal by TTL?}
    F -- Not yet --> G[Continue using token and monitor]
    F -- Yes --> H{renewable and still eligible?}
    H -- No --> E
    H -- Yes --> I[POST auth/token/renew-self]
    I --> J{Renew succeeded?}
    J -- Yes --> K[Update new TTL, continue]
    J -- No --> E
    E --> L{Obtained new token?}
    L -- Yes --> K
    L -- No --> M[Report error, do not use empty token]
```

### Cases requiring special attention

| State | Reference decision | Reason |
| --- | --- | --- |
| Long `ttl`, `renewable=true` | Keep the token and let the lifecycle mechanism manage it. | No need to renew after every request. |
| Expiring `ttl`, `renewable=true` | Attempt scheduled renewal before deadline; prepare re-login fallback. | The renewable flag does not override max TTL or backend constraints. |
| Expiring `ttl`, `renewable=false` | Prepare to re-login with workload identity or rotate the token. | `renew-self` cannot make an unrenewable token renewable. |
| `ttl` near 0, lookup API fails | Investigate token expiry/revocation, lookup permissions, and network. | Insufficient evidence to infer a single cause from the error alone. |
| `period > 0` and renewable | Renew the periodic token on time; check explicit max TTL. | Periodic tokens can extend by period, but are not immortal. |
| `type=batch` | Plan issuance of a new batch token via an appropriate provisioning flow. | Batch tokens do not support renewal like service tokens. |
| Token lookup works but KV returns `403` | Check ACLs on the KV path. | Ability to authenticate and permission to read a secrets engine are two separate concerns. |

## 5. Renewing a token with the Vault HTTP API

To renew **the exact token currently in use**, Vault exposes:

```http
POST /v1/auth/token/renew-self HTTP/1.1
Host: vault.example.internal:8200
X-Vault-Token: <current-vault-token>
Content-Type: application/json

{"increment": "15m"}
```

`increment` is the **requested** extension duration, not a guaranteed new TTL. Vault may cap it based on policies, auth mount, max TTL, or remaining lifetime of the token chain; in some cases it will report that the token cannot be renewed. Token renewal responses typically carry fields under the `auth` object, such as `auth.lease_duration` and `auth.renewable`; do not confuse them with `data.ttl` from `lookup-self`.

**Recommended operational workflow:**

1. Use a lifecycle-aware session manager when Spring Vault is configured to self-authenticate.
2. If operating manually in a test environment, first fetch metadata via lookup to verify the token is still usable, `renewable`, token type, and visible bounds.
3. Perform `renew-self` **once in a controlled manner** and read the response; if Vault returns a shorter TTL than requested, honor the actual TTL.
4. When renewal fails, transition to the re-login branch or operational alert. Never loop `renew-self` indefinitely, because max TTL does not disappear across retries.

For **periodic tokens**, timely renewal can reset the TTL to the period. However, tokens with `explicit_max_ttl` or revocation constraints can still expire. For standard tokens, `renewable=true` does not mean validity can be extended forever.

## 6. Reading token lookup in Java via `VaultTemplate`

In Spring Vault, a minimal way to inspect the current token's metadata is calling the `lookup-self` endpoint via `VaultOperations.read`. Example for Java 17+:

```java
import java.time.Duration;
import java.util.Map;
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class VaultTokenInspector {
    private final VaultOperations vault;

    public VaultTokenInspector(VaultOperations vault) {
        this.vault = vault;
    }

    public TokenStatus lookupSelf() {
        // VaultOperations uses the token supplied by SessionManager.
        VaultResponse response = vault.read("auth/token/lookup-self");
        Map<String, Object> data = response == null ? null : response.getData();
        if (data == null) {
            throw new IllegalStateException("Vault returned no token metadata");
        }

        Object ttlField = data.get("ttl");
        Object renewableField = data.get("renewable");
        if (!(ttlField instanceof Number ttl)
                || !(renewableField instanceof Boolean renewable)) {
            throw new IllegalStateException("Token lookup response is missing ttl/renewable");
        }

        return new TokenStatus(Duration.ofSeconds(ttl.longValue()), renewable);
    }

    public record TokenStatus(Duration ttlRemaining, boolean renewable) { }
}
```

This example **only reads** metadata and does not renew the token itself. Every `read` call requires a token obtained by `VaultOperations` through the session manager; if the session can no longer supply a valid token, an authentication error may happen before or during the lookup. If the session manager previously renewed or re-logged in, lookup inspects the **updated current token**, not necessarily the older token you were investigating.

Avoid exposing `TokenStatus` on a public HTTP endpoint; TTL/policy/token metadata can help attackers infer security configuration. If monitoring is needed, export filtered metrics and restrict viewer access. When using WebFlux, choose `ReactiveVaultOperations` and an appropriate reactive session manager; do not call blocking `VaultOperations.read(...)` directly on the Netty event loop.

### Should you call renew with `vault.write(...)`?

At the HTTP level, `vault.write("auth/token/renew-self", Map.of("increment", "15m"))` maps to `POST /v1/auth/token/renew-self`. However, in an application with a session manager governing the token, manual renewal can **conflict with the renewal schedule and token state** maintained by the session manager. Let Spring Vault's lifecycle mechanism handle renewal, or design a single clear owner for renewal instead of having multiple layers intervene simultaneously.

## 7. Relationship with `SessionManager` and workload authentication

| Mechanism | Implication for lookup/renew | Configuration risk |
| --- | --- | --- |
| `SimpleSessionManager` | Acquires and holds a token for use; does not automatically run renew/re-login lifecycles like the lifecycle manager. | The token can expire in a long-running process. |
| `LifecycleAwareSessionManager` | Tracks token lifecycle, schedules renewal or re-login under supported conditions. | Requires proper client auth and permissions; re-login credentials must also remain valid. |
| `ReactiveLifecycleAwareSessionManager` | Reactive-oriented equivalent when using `ReactiveVaultTemplate`. | Some auth mechanisms/SDKs may not fully support reactive flows; verify version support. |
| Static token supplied by configuration | Uses a pre-issued token without necessarily having a replacement mechanism. | When the token expires and cannot be renewed, the application needs a new external source. |

For **Kubernetes authentication**, re-login depends on the JWT/service account token the workload can read at that time. For **AppRole**, the token may be non-renewable or hit a limit; if the SecretID is single-use or has exceeded its TTL, re-login will fail even though the previous token worked. With AWS/Azure/GCP auth, a new session depends on generating fresh cloud identity evidence. Therefore, test **both renew and re-login** for your specific mechanism.

A common mistake is seeing `renewable=true` from lookup and assuming the system will always renew automatically. The flag returned by Vault is only a **property of the token**, while actual renewal depends on the session manager, application config, permissions, network, and ability to reach Vault. Conversely, `renewable=false` does not rule out obtaining a **new token** via the authentication method, provided valid login credentials remain.

## 8. Monitoring, error handling, and integration testing

Useful monitoring signals include remaining TTL per workload group, renew success/failure counts, re-login counts, login duration, `401/403` errors on token APIs, and `403` authorization errors on secrets engines. When emitting metrics, use workload names and error categories; **never** use token IDs, accessors, SecretIDs, JWTs, or secret values as metric labels.

| Symptom | Possible interpretation | Check / remediation |
| --- | --- | --- |
| `lookup-self` returns `403` | Invalid token, missing self-lookup permission, or another policy restriction. | Check session, `default` policy, request path, and audit logs; avoid assuming it always means expired token. |
| `lookup-self` returns `401` or auth error | Wrong/missing/expired or revoked token; Vault error behavior depends on context. | Verify token source, auth flow, and issuance time; attempt re-login with valid credentials. |
| `renewable=true` yet renew fails | Max TTL limit, parent token limit, permissions, revocation, or infrastructure failure. | Inspect server response, `explicit_max_ttl`, auth mount, policies, and sanitized logs. |
| Renew succeeds but TTL is lower than requested | Vault enforced a TTL ceiling or token constraint. | Use the actual returned TTL and prepare re-login before expiration. |
| KV/Transit/PKI returns `403` after successful lookup | Valid token, but policy lacks capabilities on the API path. | Check ACLs for `secret/data/...`, `transit/encrypt/...`, or `pki/issue/...`. |
| `ttl` seems out of sync with host time | Clock skew, stale lookup result, or unit mismatch. | Synchronize clocks, inspect `expire_time`, and compute TTL in seconds from a fresh response. |
| System logs in repeatedly under concurrent traffic | Broken session cache/renew scheduling or creating a new client per request. | Use one properly configured and reused session manager; measure token API traffic. |

An integration test suite using a test Vault (and test workload identity) should cover:

| Test case | Setup | Expected outcome |
| --- | --- | --- |
| Look up new token | Log in with a token having a defined TTL and `lookup-self` permission. | `ttl > 0` for finite tokens, `renewable` and `type` match configuration. |
| TTL counts down | Perform two lookups separated by an appropriate interval. | Second TTL is no greater than the first if no renew/re-login intervened; allow timing tolerance. |
| Successful renewal | Renewable token, not at limit; renew before expiry. | Vault returns a valid new TTL and the token works afterward. |
| Non-renewable token | Issue a token disallowing renewal; trigger renew in test environment. | Renewal is rejected; application transitions cleanly to re-login/rotation flow. |
| Max TTL reached | Token with a short absolute TTL cap. | Further renewal may be rejected or capped without infinite retries. |
| Token revoked | Revoke the test token and look it up again. | Lookup fails; application detects it and stops using the revoked credential. |
| Network failure during renew | Simulate Vault timeout with bounded retry. | Session recovers when possible, otherwise fails cleanly without leaking tokens. |
| AppRole SecretID exhausted | Initial login succeeds with single-use SecretID, then token cannot renew. | Re-login with old SecretID fails; requires issuing a new SecretID. |
| Valid token lacking KV permission | Use a token with `lookup-self` but no `read` on the KV path. | Lookup succeeds; KV read returns `403`, isolating it as an ACL issue. |

With Spring WebFlux applications, also verify timeouts and renew/login behavior without blocking the event loop; avoid calling `.block()` arbitrarily just to inspect tokens. For dynamic secrets, write separate lease tests checking `lease_id`, `lease_duration`, and lease renew/revoke; **token lookup cannot replace lease lookup**.

## 9. Practice scenario: 90 seconds TTL left, renewable=true

The `payments-api` service uses Spring Vault, logs in via AppRole, and reads `secret/data/payments/db` on KV v2. At 10:00, an operator calls `auth/token/lookup-self` and sees:

```json
{
  "data": {
    "ttl": 90,
    "renewable": true,
    "creation_ttl": 1800,
    "explicit_max_ttl": 3600,
    "period": 0,
    "type": "service",
    "path": "auth/approle/login"
  }
}
```

**Question 1: Is it guaranteed the token can be renewed for another 30 minutes?** No. `renewable=true` only indicates the token has renewable capability; max TTL and auth mount/role limits can cause the request to be truncated or denied.

**Question 2: Should renew be called after every KV call?** No. If `LifecycleAwareSessionManager` is already used, inspect the current renewal mechanism and observe its results. If managed manually, use a single unified renewal coordinator running ahead of expiry with an appropriate safety margin.

**Question 3: If renewal fails, can the service re-login with AppRole?** Possibly, **if** RoleID/SecretID are still valid, SecretID has not exceeded its TTL or use count, and the Vault role still allows it. If a single-use SecretID has been consumed, a new SecretID must be issued and distributed.

**Question 4: Does 90 seconds of remaining token TTL guarantee a 2-minute PKI request will succeed?** No. The request may succeed or fail depending on when Vault authenticates and processes it, policies, and timeouts. Do not rely on TTL as a completion guarantee; design retries/idempotency and renew before starting long operations.

## 10. Implementation takeaways

- **Lookup-self is a point-in-time observation:** `GET /v1/auth/token/lookup-self` returns `data.ttl` in seconds and `data.renewable`; TTL can drop immediately afterward.
- **`renewable=true` is not a promise of infinite renewal:** always consider max TTL, token type, and the actual `renew-self` response.
- **Prefer centralized token management:** use the lifecycle-aware session manager appropriate for Spring Vault/Spring Cloud Vault; avoid duplicate renewals across layers.
- **Token renewal differs from re-login and lease renewal:** workload credentials govern whether a new token can be obtained; dynamic secret leases have their own lifecycle.
- **Protect metadata and credentials:** log only sanitized diagnostic details, never exposing token IDs, accessors, SecretIDs, or business secrets.

Practicing token lookup properly helps **SPRING_VAULT** applications clearly see remaining Vault token lifetime, anticipate when renewal or re-authentication is needed, and maintain secure access to KV, Transit, and PKI. Combining lookup with session management, monitoring, error handling, and integration testing is the reliable way to operate token lifecycles in Java systems.
